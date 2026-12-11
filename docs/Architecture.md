# <div align="center">AESIL - Connect 架構</div>

## <div align="center">目錄與檔案用途</div>

> ★ AESIL-Connect 提供 MAVLink 通訊轉發, 將飛控資料分送至 UDP 端點或 WebSocket Client, 並將用戶端指令回傳至來源

```text
AESIL-Connect/
|
|-- mavproxy_pkg/                       # MAVLink 與多個 UDP 端點之間的雙向轉發功能包
|   |-- mavproxy_pkg/                   # Python 模組目錄
|   |   |-- mavproxy_node.py            # 主入口, 宣告 ROS2 參數, 組裝轉發元件與收發計時器
|   |   |-- base_mavproxy/
|   |   |   `-- _base_mavproxy.py       # BaseMavProxy, 來源解析, 輸出端點與逾時參數驗證
|   |   `-- mavproxy/
|   |       `-- _mavproxy.py            # MavProxy, 飛控連線, 雙向轉發, 心跳檢查與斷線重連
|   |
|   |-- launch/
|   |   |-- mavproxy.launch             # 對外啟動入口, 傳入 MAVLink 來源與 YAML 路徑
|   |   `-- node.launch                 # 載入 YAML 並啟動 mavproxy_node
|   `-- config/
|       `-- mavproxy.yaml               # mav_source, mav_outputs, 訊息逾時與重連間隔
|
`-- mavbridge_pkg/                      # MAVLink 與 WebSocket 之間的雙向橋接功能包
    |-- mavbridge_pkg/                  # Python 模組目錄
    |   |-- mavbridge_node.py           # 主入口, 選擇橋接實作並整合 ROS2 與 asyncio 迴圈
    |   `-- mavsocket/
    |       `-- _mavsocket.py           # MavSocket, MAVLink / WebSocket binary 轉發與 Client 管理
    |
    |-- launch/
    |   |-- mavbridge.launch            # 對外啟動入口, 選擇橋接類型, 來源與 YAML 路徑
    |   `-- node.launch                 # 載入 YAML 並啟動 mavbridge_node
    `-- config/
        `-- mavsocket.yaml              # source, WebSocket 位址, 連接埠, 佇列及重連設定
```

---

## <div align="center">執行流程</div>

### MAVLink / UDP 轉發

```text
mavproxy.launch -> node.launch + mavproxy.yaml
    |
    v
mavproxy_node.py
    |
    |-- ROS2 參數 -> MavProxy(BaseMavProxy)
    |-- timer -> step() -> 收訊, 轉發與重連檢查
    `-- ExitStack -> 停止計時器並釋放連線
```

```text
飛控 / MAVLink 來源
    |
    v
MavProxy <----> UDP Client A
    |    <----> UDP Client B
    `--------> 其他 mav_outputs 端點
```


### MAVLink / WebSocket 橋接

```text
mavbridge.launch -> node.launch + mavsocket.yaml
    |
    v
mavbridge_node.py
    |
    |-- bridge_type = socket -> MavSocket
    `-- asyncio 迴圈 -> ROS2 spin_once + MAVLink 收發 + WebSocket Server
```

```text
MAVLink Source <----> MavSocket <----> WebSocket Client A
                                <----> WebSocket Client B
```

### 兩個功能包串接

```text
飛控串列裝置
    |
    v
mavproxy_pkg
    |-- udpout:127.0.0.1:14560 -> mavbridge_pkg -> WebSocket Clients
    `-- udpout:127.0.0.1:14570 -> 其他 MAVLink 應用
```
---
