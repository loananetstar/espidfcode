#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_log.h"

// Task 4: FIXED CHANNEL TRANSMITTER
// Lock to Channel 6 and force 802.11n to ensure CSI compatibility.

static const uint8_t raw_pkt_header[] = {
    0x08, 0x00, 0x00, 0x00,                         // Frame Control, Duration
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff,             // Destination (Broadcast)
    0x22, 0x22, 0x22, 0x22, 0x22, 0x22,             // Source
    0xff, 0xff, 0xff, 0xff, 0xff, 0xff,             // BSSID
    0x00, 0x00                                      // Sequence
};

void app_main()
{
    printf("TASK 4: TRANSMITTER ALIGNMENT (CH 6 / 11N)\n");

    nvs_flash_init();
    esp_netif_init();
    esp_event_loop_create_default();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    esp_wifi_init(&cfg);
    esp_wifi_set_storage(WIFI_STORAGE_RAM);
    esp_wifi_set_mode(WIFI_MODE_STA);
    
    // Force 802.11n for CSI-compatible OFDM symbols
    esp_wifi_set_protocol(WIFI_IF_STA, WIFI_PROTOCOL_11N);
    
    esp_wifi_start();
    esp_wifi_set_ps(WIFI_PS_NONE);
    esp_wifi_set_channel(6, WIFI_SECOND_CHAN_NONE);

    uint8_t pkt[128];
    memset(pkt, 0, sizeof(pkt));
    memcpy(pkt, raw_pkt_header, sizeof(raw_pkt_header));

    while (1) {
        // Burst 10 packets then short sleep to avoid flooding the stack too hard
        for (int i = 0; i < 10; i++) {
            esp_wifi_80211_tx(WIFI_IF_STA, pkt, sizeof(pkt), true);
        }
        vTaskDelay(pdMS_TO_TICKS(100)); // ~100 packets/sec
    }
}
