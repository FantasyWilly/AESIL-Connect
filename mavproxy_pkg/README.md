## <div align="center">MAVProxy</div>

  > 方法 1

  - *Step1* 將 mavproxy.launch 複製至 HOME 底下

    ```bash
    cp ~/<your_path>/mavproxy_pkg/launch/mavproxy.launch ~/ 
    ```

  - *Step2* 修改 mavproxy.launch 檔

    ```xml
    <arg name="mav_source" default="/dev/ttyACM0:57600" description="device or URL"/>
    ```
    ---

  - *Step3* 開啟 launch 檔

    ```bash
    ros2 launch mavproxy.launch
    ```
    ---

  > 查看可修改參數

  ```bash
  ros2 launch mavproxy_pkg mavproxy.launch --show-args
  ```

  ---

