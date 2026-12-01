// Wi-Fi : connexion rapide au reveil (canal et point d'acces memorises), point d'acces de
// configuration avec portail captif si aucun reseau n'est configure ou joignable, mDNS, OTA.
#pragma once

#include <Arduino.h>

void netBegin();
void netLoop();
bool netConnected();
bool netConfigMode();   // point d'acces de configuration ouvert
String netIp();
