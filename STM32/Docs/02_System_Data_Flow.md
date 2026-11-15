# 2. Mô hình Luồng Dữ liệu (System Data Flow)

Hệ thống được thiết kế theo nguyên lý luồng dữ liệu một chiều (Unidirectional Data Flow), đảm bảo dữ liệu chạy mượt mà từ ngắt phần cứng (dưới lên) và lệnh điều khiển (trên xuống) qua trạm trung chuyển RTE.

## A. Luồng thu thập dữ liệu (Bottom-Up)

```text
[ PHẦN CỨNG SENSOR ]
         |
(Sóng siêu âm phản xạ)
         V
[ MCAL_Timer ]  <-- Kích hoạt ngắt TIM1_CC_IRQHandler, bắt thời điểm cạnh lên/xuống.
         |
(Callback với giá trị Capture)
         V
[ EAL_RadarHw ] <-- Tính toán Delta Ticks (loại bỏ nhiễu tràn số Timer 16-bit).
         |
(Lưu vào bộ đệm thô)
         V
[ RTE (Data Warehouse) ] <-- Chứa 4 mảng Ticks thô.
         |
(Vòng lặp Task SENS_25)
         V
[ CDD_Fusion ]  <-- Biến đổi Ticks -> cm, lọc Outlier/Median/Kalman, nội suy 2 mắt ảo.
         |
(Ghi đè bằng Mutex)
         V
[ RTE (Data Warehouse) ] <-- Chứa mảng 6 khoảng cách logic (cm) sạch sẽ.
```

## B. Luồng Nghiệp vụ Ứng dụng (Top-Down)

```text
[ RTE (Data Warehouse) ]
         |
(Task SWC_50 đọc mảng 6 khoảng cách & trạng thái cần số)
         V
[ AppL_SwcRadar ] <-- Đánh giá vùng nguy hiểm (Đỏ, Cam, Vàng, Xanh).
         |
(Ra quyết định)
         |----------------------------------+
         V                                  V
[ RTE_Call_Buzzer ]                 [ RTE_Send_RadarComStatus ]
         |                                  |
(Chuyển tiếp)                       (Chuyển tiếp)
         V                                  V
[ EAL_Buzzer ]                      [ Services_Com_Manager ]
         |                                  |
(Đảo mức Logic)                     (Đóng gói 8 bytes CAN / NMEA String)
         V                                  |
[ MCAL_Dio ]                        +-------+-------+
         |                          V               V
(Bật/Tắt Còi)                   [ EAL_CanIf ]   [ Services_Log ]
                                    |               |
                                    V               V
                                [ MCAL_Can ]    [ MCAL_Uart ]
```

## C. Luồng Chẩn đoán và Quản lý Lỗi (Diagnostics & Events)

```text
[ RTE_Read_Ticks ]          [ Swc_Radar (Cần số) ]          [ Cdd_Eeprom ]
         |                            |                           |
         +----------------------------+---------------------------+
                                      | (Báo cáo Event Status)
                                      V
                        [ DEM (Diagnostic Event Manager) ]
                                      |
                     (Debounce -> Confirm -> Chụp Snapshot)
                                      |
      +-------------------------------+-------------------------------+
      |                               |                               |
      V                               V                               V
[ Cdd_Eeprom (AT24C02) ]    [ DCM (Dịch vụ 0x14/0x19) ]       [ Dcm_Dsl (S3 Timer) ]
      |                               |                               |
(Lưu 8B/Record)              (Truy vấn trạng thái)           (Bảo vệ phiên chẩn đoán)
      |                               |                               |
      V                               V                               |
[ MCAL_I2C ]                     [ CanTp ] <--------------------------+
                                      |
                                 [ EAL_CanIf ]
                                      |
                                 [ MCAL_CAN ]
                                      |
                             [ UDS TESTER (GUI) ]
```
