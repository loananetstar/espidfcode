#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"

static const char *TAG = "CSI_TX_V2";

static const uint8_t raw_pkt_header[] = {
    0x08, 0x00, 0x00, 0x00,                         // Frame Control, Duration
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff,             // Destination (Broadcast)
    0x33, 0x33, 0x33, 0x33, 0x33, 0x33,             // Source
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff,             // BSSID
    0x00, 0x00                                      // Sequence
};

void app_main() {
    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    
    // FORCE 802.11n to ensure we use OFDM (Required for CSI)
    ESP_ERROR_CHECK(esp_wifi_set_protocol(WIFI_IF_STA, WIFI_PROTOCOL_11N));
    
    ESP_ERROR_CHECK(esp_wifi_start());
    esp_wifi_set_ps(WIFI_PS_NONE);

    // Stay on Channel 6 for test stability
    esp_wifi_set_channel(6, WIFI_SECOND_CHAN_NONE);

    uint8_t pkt[128];
    memset(pkt, 0, sizeof(pkt));
    memcpy(pkt, raw_pkt_header, sizeof(raw_pkt_header));

    ESP_LOGI(TAG, "TRANSMITTER STARTING ON CH 6 (802.11n forced)");

    while (1) {
        // High rate transmit
        for (int i = 0; i < 50; i++) {
            esp_wifi_80211_tx(WIFI_IF_STA, pkt, sizeof(pkt), true);
        }
        vTaskDelay(pdMS_TO_TICKS(100)); // ~500 packets/sec
    }
}
