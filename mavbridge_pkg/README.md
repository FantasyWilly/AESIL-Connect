## <div align="center">MAVBridge</div>

  > 方法 1

  - *Step1* 將 mavbridge.launch 複製至 HOME 底下

    ```bash
    cp ~/<your_path> mavbridge_pkg/launch mavbridge.launch ~/ 
    ```

  - *Step2* 修改 mavbridge.launch 檔

    ```xml
    <arg name="bridge_type" default="socket"                  description="socket"/>
    <arg name="source"      default="udpin:127.0.0.1:14560"   description="device or URL"/>
    ```
    ---

  - *Step3* 開啟 launch 檔

    ```bash
    ros2 launch mavbridge.launch
    ```
    ---

  > 查看可修改參數

  ```bash
  ros2 launch mavbridge_pkg mavbridge.launch --show-args
  ```

  ---

