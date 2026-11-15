# 3. Cơ chế Xử lý Ngắt Bất Đồng Bộ (Interrupt Handling Sequence)

Để đảm bảo tính độc lập (Decoupling) tuyệt đối, tầng `MCAL` không được phép gọi ngược (include) các hàm của tầng trên (`EAL`, `Services`). Dự án sử dụng cơ chế **Function Pointer (Con trỏ hàm)** để đăng ký và định tuyến tín hiệu ngắt.

Dưới đây là một kịch bản điển hình khi xe nhận được một luồng dữ liệu CAN (Ví dụ: Lệnh UDS từ Tester).

### Giai đoạn 1: Khởi tạo "Đường Ống" (Initialization Phase)
Khi cấp nguồn, hàm `Os_Init()` (bên trong `Services/Src/Os.c`) sẽ lần lượt gọi các hàm khởi tạo:

```text
1. Os_Init() gọi Eal_CanIf_Init()
   |
   +-> Eal_CanIf_Init() gọi Mcal_Can_RegisterRxCallback(Eal_CanIf_McalRxIsrCallback)
       |
       +-> MCAL_CAN lưu trữ địa chỉ của hàm Eal_CanIf_McalRxIsrCallback vào biến con trỏ s_CanRxCallback.
       
2. Os_Init() khởi tạo Hàng đợi (Queue)
   |
   +-> xCanRxQueue = xQueueCreate(...)
```

### Giai đoạn 2: Xảy ra Ngắt Phần Cứng (Hardware Interrupt)
Tester gửi một gói tin CAN vào mạng. Bộ lọc phần cứng của STM32 cho phép gói tin lọt vào FIFO0.

```text
[ PHẦN CỨNG ]             [ TẦNG MCAL ]
=============             =============
      |                         |
(Gói CAN lọt vào)               |
      V                         |
[ NVIC (Ngắt) ] ----------------> HAL_CAN_RxFifo0MsgPendingCallback()
                                |
                                +-> Mcal bốc gói tin từ thanh ghi phần cứng ra biến.
                                |
                                +-> Mcal kiểm tra biến con trỏ hàm:
                                    if (s_CanRxCallback != NULL) {
                                        s_CanRxCallback(&rxFrame); // Bắn dữ liệu lên tầng trên!
                                    }
```

### Giai đoạn 3: Rời khỏi Ngắt và Đánh thức RTOS (Deferred Interrupt Processing)
Không nên xử lý giao thức CAN phức tạp bên trong ngắt (sẽ làm treo hệ thống). Tầng EAL chỉ làm nhiệm vụ đẩy gói tin vào Hàng đợi (Queue) và đánh thức Task.

```text
[ TẦNG EAL ]                [ TẦNG SERVICES (OS) ]
============                ======================
      |                               |
[ Eal_CanIf_McalRxIsrCallback ]       |
      |                               |
      +-------------------------------> Os_CanRx_PushFromISR(CanId, Dlc, Data)
                                      |
                                      +-> xQueueSendFromISR(xCanRxQueue, ...)
                                      |
                                      +-> Đánh thức vTask_CanRx (Priority Cao)
                                      |
                                      +-> portYIELD_FROM_ISR() (Yêu cầu chuyển Task ngay khi thoát ngắt)
```

### Giai đoạn 4: Xử lý Hậu kỳ trong Task (Task Context Processing)
Ngay khi thoát ngắt, Kernel FreeRTOS chuyển quyền điều khiển cho `vTask_CanRx`.

```text
[ TẦNG SERVICES (OS Task) ]            [ TẦNG SERVICES / EAL ]
===========================            =======================
      |                                           |
[ vTask_CanRx ]                                   |
      |                                           |
      +-> Lấy gói tin ra khỏi xCanRxQueue.        |
      |                                           |
      +-> Gọi Eal_CanIf_RxIndication() ---------->|
                                                  |
                                                  +-> Phân loại CAN ID:
                                                      - Nếu 0x7E0: Chuyển cho CanTp_RxIndication()
                                                      - Nếu 0x5xx: Chuyển cho CanNm_RxIndication()
                                                      - Nếu 0x200: Chuyển cho Com_Manager_RxIndication()
```
