#pragma once

// Copy to secrets.h and fill in values. Never commit secrets.h.
static const char WIFI_SSID[] = "your-wifi";
static const char WIFI_PASSWORD[] = "your-wifi-password";
static const char SERVER_BASE_URL[] = "https://camera.example.com";
static const char DEVICE_TOKEN[] = "same-long-random-token-as-server";
static const char SESSION_ID[] = "my-device";
// PEM root CA that validates the HTTPS certificate served by your domain.
static const char ROOT_CA[] = R"PEM(
-----BEGIN CERTIFICATE-----
replace-with-root-ca-certificate
-----END CERTIFICATE-----
)PEM";

