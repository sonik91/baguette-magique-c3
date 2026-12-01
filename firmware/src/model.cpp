#include "model.h"
#include <LittleFS.h>
#include <vector>
#include "config.h"

enum LayerType : uint8_t { CONV1D = 1, MAXPOOL1D = 2, GAP = 3, DENSE = 4, SOFTMAX = 5 };

struct Layer {
  LayerType type;
  uint16_t k = 0, in = 0, out = 0, pool = 0;
  bool relu = false;
  std::vector<float> w, b;
};

struct Model {
  bool ok = false;
  uint16_t length = 0, channels = 0;
  std::vector<float> scale;
  std::vector<String> labels;
  String trained;
  uint32_t params = 0, bytes = 0;
  std::vector<Layer> layers;
  size_t maxBuffer = 0;
};

static Model model;
static std::vector<float> bufA, bufB;

// ---------------------------------------------------------------- lecture
struct Reader {
  File& f;
  bool ok = true;
  template <typename T> T get() {
    T v{};
    if (f.read((uint8_t*)&v, sizeof(T)) != sizeof(T)) ok = false;
    return v;
  }
  void floats(std::vector<float>& dst, size_t n) {
    dst.resize(n);
    if (f.read((uint8_t*)dst.data(), n * sizeof(float)) != n * sizeof(float)) ok = false;
  }
};

static bool parse(File& f, Model& m) {
  Reader r{f};
  char magic[4];
  if (f.read((uint8_t*)magic, 4) != 4 || memcmp(magic, "WMDL", 4) != 0) return false;
  if (r.get<uint16_t>() != 1) return false;
  uint16_t jsonLen = r.get<uint16_t>();
  String json;
  json.reserve(jsonLen);
  for (uint16_t i = 0; i < jsonLen && f.available(); i++) json += (char)f.read();
  JsonDocument doc;
  if (deserializeJson(doc, json)) return false;
  m.length = doc["length"] | 0;
  m.channels = doc["channels"] | 0;
  m.trained = doc["trained"] | "";
  for (JsonVariant v : doc["labels"].as<JsonArray>()) m.labels.push_back(v.as<const char*>());
  for (JsonVariant v : doc["scale"].as<JsonArray>()) m.scale.push_back(v.as<float>());
  if (m.length < 8 || m.channels != 6 || m.scale.size() != 6 || m.labels.size() < 2) return false;

  uint16_t n = r.get<uint16_t>();
  uint32_t L = m.length, C = m.channels;
  m.maxBuffer = L * C;
  for (uint16_t i = 0; i < n && r.ok; i++) {
    Layer l;
    l.type = (LayerType)r.get<uint8_t>();
    switch (l.type) {
      case CONV1D:
        l.k = r.get<uint16_t>(); l.in = r.get<uint16_t>(); l.out = r.get<uint16_t>();
        l.relu = r.get<uint8_t>();
        if (l.in != C || l.k == 0) return false;
        r.floats(l.w, (size_t)l.k * l.in * l.out);
        r.floats(l.b, l.out);
        C = l.out;
        break;
      case MAXPOOL1D:
        l.pool = r.get<uint16_t>();
        if (l.pool == 0) return false;
        L /= l.pool;
        break;
      case GAP:
        L = 1;
        break;
      case DENSE:
        l.in = r.get<uint16_t>(); l.out = r.get<uint16_t>();
        l.relu = r.get<uint8_t>();
        if (l.in != L * C) return false;
        r.floats(l.w, (size_t)l.in * l.out);
        r.floats(l.b, l.out);
        L = 1;
        C = l.out;
        break;
      case SOFTMAX:
        break;
      default:
        return false;
    }
    if (L == 0) return false;
    m.params += l.w.size() + l.b.size();
    m.maxBuffer = max<size_t>(m.maxBuffer, (size_t)L * C);
    m.layers.push_back(std::move(l));
  }
  m.bytes = f.size();
  return r.ok && L == 1 && C == m.labels.size();
}

bool modelLoad(const char* path) {
  File f = LittleFS.open(path, "r");
  if (!f) return false;
  Model m;
  bool ok = parse(f, m);
  f.close();
  if (!ok) return false;
  m.ok = true;
  model = std::move(m);
  bufA.assign(model.maxBuffer, 0);
  bufB.assign(model.maxBuffer, 0);
  return true;
}

bool modelLoaded() { return model.ok; }

void modelInfo(JsonObject o) {
  o["loaded"] = model.ok;
  if (!model.ok) return;
  JsonArray labels = o["labels"].to<JsonArray>();
  for (auto& l : model.labels) labels.add(l);
  o["length"] = model.length;
  o["params"] = model.params;
  o["bytes"] = model.bytes;
  o["trained"] = model.trained;
}

// ---------------------------------------------------------------- calcul
// Reechantillonnage lineaire du geste a model.length pas (meme formule que tools/wandmodel.py)
static void prepare(const Gesture& g, float* x) {
  uint32_t L = g.len, N = model.length;
  for (uint32_t i = 0; i < N; i++) {
    float t = N > 1 ? (float)i * (L - 1) / (N - 1) : 0;
    uint32_t i0 = (uint32_t)t;
    if (i0 > L - 1) i0 = L - 1;
    uint32_t i1 = min(i0 + 1, L - 1);
    float f = t - i0;
    const ImuSample& a = g.samples[i0];
    const ImuSample& b = g.samples[i1];
    for (int c = 0; c < 3; c++) {
      x[i * 6 + c] = (a.a[c] * (1 - f) + b.a[c] * f) / model.scale[c];
      x[i * 6 + 3 + c] = (a.g[c] * (1 - f) + b.g[c] * f) / model.scale[3 + c];
    }
  }
}

bool modelPredict(const Gesture& g, Prediction& p) {
  p = Prediction();
  if (!model.ok || g.len < 2) return false;
  float* in = bufA.data();
  float* out = bufB.data();
  uint32_t L = model.length, C = model.channels;
  prepare(g, in);

  for (const Layer& l : model.layers) {
    switch (l.type) {
      case CONV1D: {
        int padL = (l.k - 1) / 2;
        for (uint32_t t = 0; t < L; t++) {
          for (uint16_t o = 0; o < l.out; o++) {
            float s = l.b[o];
            for (uint16_t k = 0; k < l.k; k++) {
              int ti = (int)t + k - padL;
              if (ti < 0 || ti >= (int)L) continue;
              const float* xi = in + ti * C;
              const float* w = l.w.data() + ((size_t)k * l.in) * l.out + o;
              for (uint16_t i = 0; i < l.in; i++) s += xi[i] * w[(size_t)i * l.out];
            }
            out[t * l.out + o] = l.relu && s < 0 ? 0 : s;
          }
        }
        C = l.out;
        break;
      }
      case MAXPOOL1D: {
        uint32_t Lo = L / l.pool;
        for (uint32_t t = 0; t < Lo; t++)
          for (uint32_t c = 0; c < C; c++) {
            float m = in[(t * l.pool) * C + c];
            for (uint16_t j = 1; j < l.pool; j++) m = max(m, in[(t * l.pool + j) * C + c]);
            out[t * C + c] = m;
          }
        L = Lo;
        break;
      }
      case GAP: {
        for (uint32_t c = 0; c < C; c++) {
          float s = 0;
          for (uint32_t t = 0; t < L; t++) s += in[t * C + c];
          out[c] = s / L;
        }
        L = 1;
        break;
      }
      case DENSE: {
        for (uint16_t o = 0; o < l.out; o++) {
          float s = l.b[o];
          for (uint16_t i = 0; i < l.in; i++) s += in[i] * l.w[(size_t)i * l.out + o];
          out[o] = l.relu && s < 0 ? 0 : s;
        }
        L = 1;
        C = l.out;
        break;
      }
      case SOFTMAX: {
        float m = in[0];
        for (uint32_t c = 1; c < C; c++) m = max(m, in[c]);
        float sum = 0;
        for (uint32_t c = 0; c < C; c++) { out[c] = expf(in[c] - m); sum += out[c]; }
        for (uint32_t c = 0; c < C; c++) out[c] /= sum;
        break;
      }
    }
    std::swap(in, out);
  }

  int best = 0;
  for (uint32_t c = 1; c < C; c++) if (in[c] > in[best]) best = c;
  p.index = best;
  p.label = model.labels[best];
  p.confidence = in[best];
  p.isSpell = p.label.length() && p.label[0] != OTHER_PREFIX;
  return true;
}
