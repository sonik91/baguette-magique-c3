// Page de la baguette (http://<nom>.local), API JSON, WebSocket temps reel (port 81),
// envoi du modele et mise a jour du firmware par Wi-Fi.
#pragma once

#include <Arduino.h>

void webBegin();
void webLoop();
void webBroadcast(const String& json);  // a tous les clients WebSocket
bool webBusy();                         // envoi de fichier en cours : pas de veille
