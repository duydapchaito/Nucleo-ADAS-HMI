# 1. Cấu trúc Phân tầng Kiến trúc (Architecture Layers)

Dự án áp dụng tư duy phân tầng lấy cảm hứng từ AUTOSAR (Lite-AUTOSAR), hướng tới mục tiêu **Zero-HAL** tại tầng ứng dụng. Toàn bộ mã nguồn được quy hoạch thành các module độc lập:

```text
Radar_Core_ECU/
├── MCAL/ (Microcontroller Abstraction Layer)
│   ├── Mcal_Dio.h / .c          - Đọc/ghi chân GPIO (Trigger, Buzzer)
│   ├── Mcal_Uart.h / .c         - Truyền UART2 DMA (Không chặn CPU)
│   ├── Mcal_Pwr.h / .c          - Quản lý MCU Sleep (WFI) và System Reset
│   ├── Mcal_Timer.h / .c        - Quản lý TIM1 (Input Capture + Delay), TIM2 (Encoder)
│   └── Mcal_Can.h / .c          - CAN1 Driver (Filter, TX Mailbox, RX FIFO0 ISR)
│
├── EAL/ (ECU Abstraction Layer)
│   ├── Eal_RadarHw.h / .c       - Quản lý máy trạng thái 4 mắt siêu âm (Bắn Trigger, tính Echo Ticks)
│   ├── Eal_Encoder.h / .c       - Tính toán độ lệch xung xoay của cần số
│   ├── Eal_Buzzer.h / .c        - Điều khiển còi cảnh báo (Bật, Tắt, Đảo trạng thái)
│   └── Eal_CanIf.h / .c         - Cổng định tuyến tĩnh PDU ID <-> CAN ID (0x300, 0x200, 0x7E0, 0x7E8)
│
├── CDD_MathLibs/ (Complex Device Drivers & Math Libraries)
│   ├── Cdd_Eeprom.h / .c        - Driver AT24C02 I2C an toàn đa nhiệm (Phân rã trang 8 bytes, wait standby)
│   ├── Cdd_Filter.h / .c        - Các thuật toán lọc tín hiệu số (Outlier, Median, Kalman 1D)
│   └── Cdd_Fusion.h / .c        - Pipeline hợp thể 4 mắt thật -> 6 mắt logic (Cosine Heuristic)
│
├── Services/ (System & Communication Services)
│   ├── Os.h / .c                - Nhạc trưởng RTOS (Quản lý Queue, Mutex, Tác vụ 25ms/50ms)
│   ├── Log.h / .c               - Singleton Logger bất đồng bộ qua UART DMA
│   ├── Com_Manager.h / .c       - Đóng gói bản tin COM 0x300 và chuỗi NMEA
│   ├── CanNm/                   - Máy trạng thái Network Management (0x501)
│   ├── CanTp/                   - Transport Protocol chuẩn ISO 15765-2 (Phân mảnh SF, FF, CF, FC)
│   ├── Dcm/                     - Diagnostic Communication Manager (Xử lý dịch vụ UDS: 0x10, 0x11, 0x14, 0x19, 0x22, 0x2E, 0x3E)
│   └── Dem/                     - Diagnostic Event Manager (Quản lý mã lỗi DTC, Debounce, Aging, Snapshot, NvM)
│
├── RTE/ (Runtime Environment)
│   └── Rte_Radar.h / .c         - Data Warehouse trung gian (Shadow Buffers) được bảo vệ bằng Mutex
│
└── AppL/ (Application Layer)
    └── Swc_Radar.h / .c         - Component nghiệp vụ: 4 vùng cảnh báo, logic còi bíp, đánh giá lỗi cần số (Zero-HAL)
```
