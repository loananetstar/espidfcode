#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_log.h"
#include "nvs_flash.h"
#include "esp_netif.h"

static const char *TAG = "CSI_DIAG";

// Simple unoptimized human-readable callback
static void wifi_csi_rx_cb(void *ctx, wifi_csi_info_t *info) {
    static int pkt_count = 0;
    pkt_count++;
    
    // Print in human readable format directly to the console
    ESP_LOGI(TAG, "CSI #%d | MAC: %02x:%02x:%02x:%02x:%02x:%02x | Len: %d | Invalid: %d",
             pkt_count,
             info->mac[0], info->mac[1], info->mac[2], 
             info->mac[3], info->mac[4], info->mac[5],
             info->len, 
             info->first_word_invalid);
}

void app_main(void) {
    ESP_LOGI(TAG, "====================================");
    ESP_LOGI(TAG, "ESP32 CSI Diagnostic Receiver");
    ESP_LOGI(TAG, "====================================");

    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);

    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&cfg));
    ESP_ERROR_CHECK(esp_wifi_set_mode(WIFI_MODE_STA));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_wifi_start());
    
    ESP_ERROR_CHECK(esp_wifi_set_promiscuous(true));
    esp_wifi_set_channel(6, WIFI_SECOND_CHAN_NONE);
    
    ESP_LOGI(TAG, "Wi-Fi initialized successfully");

    wifi_csi_config_t csi_cfg = {
        .lltf_en = true,
        .htltf_en = true,
        .stbc_htltf2_en = true,
        .ltf_merge_en = true,
        .channel_filter_en = true,
        .manu_scale = false,
        .shift = false,
    };
    
    ESP_ERROR_CHECK(esp_wifi_set_csi_config(&csi_cfg));
    ESP_ERROR_CHECK(esp_wifi_set_csi_rx_cb(wifi_csi_rx_cb, NULL));
    ESP_ERROR_CHECK(esp_wifi_set_csi(true));
    
    ESP_LOGI(TAG, "CSI enabled, waiting for packets...");
    
    while(1) {
        vTaskDelay(pdMS_TO_TICKS(10000));
        ESP_LOGI(TAG, "Heartbeat - Still listening...");
    }
}
