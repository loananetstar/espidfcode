#include <stdio.h>
#include <string.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "nvs_flash.h"
#include "esp_wifi.h"
#include "esp_event.h"
#include "esp_netif.h"
#include "esp_log.h"
#include "lwip/sockets.h"
#include <unistd.h>
#include "driver/uart.h"

// Task 10: PRODUCTION BINARY RECEIVER
// Connects to Board B, pings it, and dumps binary CSI data (EPSC format).

static const char *TAG = "PROD_RX";
#define DATA_UART_BAUD 921600
#define MAX_CSI_LEN 1024

static volatile uint32_t s_csi_hits = 0;
static bool s_connected = false;

/* Magic header */
#define MAGIC_WORD_0 'E'
#define MAGIC_WORD_1 'P'
#define MAGIC_WORD_2 'S'
#define MAGIC_WORD_3 'C'

typedef struct {
    uint8_t magic[4];           // "EPSC"
    uint16_t payload_len;       // little-endian
    uint8_t mac[6];
    uint8_t first_word_invalid;
    uint8_t channel;
} __attribute__((packed)) csi_header_t;

static void csi_cb(void *ctx, wifi_csi_info_t *info)
{
    if (!info || !info->buf || info->len == 0 || info->len > MAX_CSI_LEN) return;

    csi_header_t header = {
        .magic = {MAGIC_WORD_0, MAGIC_WORD_1, MAGIC_WORD_2, MAGIC_WORD_3},
        .payload_len = (uint16_t)info->len,
        .first_word_invalid = info->first_word_invalid ? 1 : 0,
        .channel = 6
    };
    memcpy(header.mac, info->mac, 6);

    // Send Header
    uart_write_bytes(UART_NUM_0, (const char *)&header, sizeof(header));
    // Send Payload
    uart_write_bytes(UART_NUM_0, (const char *)info->buf, info->len);

    __atomic_add_fetch(&s_csi_hits, 1, __ATOMIC_RELAXED);
}

void ping_task(void *pv)
{
    struct sockaddr_in dest_addr;
    dest_addr.sin_addr.s_addr = inet_addr("192.168.4.1");
    dest_addr.sin_family = AF_INET;
    dest_addr.sin_port = htons(12345);
    char payload[] = "CSI_PING";

    while(1) {
        if (s_connected) {
            int sock = socket(AF_INET, SOCK_DGRAM, IPPROTO_IP);
            if (sock >= 0) {
                sendto(sock, payload, strlen(payload), 0, (struct sockaddr *)&dest_addr, sizeof(dest_addr));
                close(sock);
            }
        }
        vTaskDelay(pdMS_TO_TICKS(10)); // 100Hz ping
    }
}

static void event_handler(void* arg, esp_event_base_t event_base,
                                int32_t event_id, void* event_data)
{
    if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_START) {
        esp_wifi_connect();
    } else if (event_base == WIFI_EVENT && event_id == WIFI_EVENT_STA_DISCONNECTED) {
        s_connected = false;
        esp_wifi_connect();
    } else if (event_base == IP_EVENT && event_id == IP_EVENT_STA_GOT_IP) {
        s_connected = true;
    }
}

void app_main()
{
    // Configure UART for high-speed binary output
    uart_config_t uart_config = {
        .baud_rate = DATA_UART_BAUD,
        .data_bits = UART_DATA_8_BITS,
        .parity = UART_PARITY_DISABLE,
        .stop_bits = UART_STOP_BITS_1,
        .flow_ctrl = UART_HW_FLOWCTRL_DISABLE
    };
    uart_param_config(UART_NUM_0, &uart_config);
    uart_driver_install(UART_NUM_0, 2048, 2048, 0, NULL, 0);

    ESP_LOGI(TAG, "PRODUCTION RECEIVER STARTING AT %d BAUD", DATA_UART_BAUD);

    ESP_ERROR_CHECK(nvs_flash_init());
    ESP_ERROR_CHECK(esp_netif_init());
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    esp_netif_create_default_wifi_sta();

    wifi_init_config_t cfg = WIFI_INIT_CONFIG_DEFAULT();
    esp_wifi_init(&cfg);

    esp_event_handler_instance_register(WIFI_EVENT, ESP_EVENT_ANY_ID, &event_handler, NULL, NULL);
    esp_event_handler_instance_register(IP_EVENT, IP_EVENT_STA_GOT_IP, &event_handler, NULL, NULL);

    wifi_config_t wifi_config = {
        .sta = { .ssid = "CSI_SOURCE", .password = "", .channel = 6 },
    };

    esp_wifi_set_mode(WIFI_MODE_STA);
    esp_wifi_set_config(WIFI_IF_STA, &wifi_config);
    esp_wifi_set_protocol(WIFI_IF_STA, WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G | WIFI_PROTOCOL_11N);
    esp_wifi_start();

    wifi_csi_config_t csi_cfg = {
        .lltf_en = true, .htltf_en = true, .stbc_htltf2_en = true, .ltf_merge_en = true
    };
    esp_wifi_set_csi_config(&csi_cfg);
    esp_wifi_set_csi_rx_cb(csi_cb, NULL);
    esp_wifi_set_csi(true);

    xTaskCreate(ping_task, "ping", 4096, NULL, 5, NULL);

    while (1) {
        vTaskDelay(pdMS_TO_TICKS(10000));
        ESP_LOGI(TAG, "ALIVE - CSI HITS IN LAST 10S: %lu", (unsigned long)__atomic_exchange_n(&s_csi_hits, 0, __ATOMIC_RELAXED));
    }
}
