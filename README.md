# PinGu 公开源管理

集中管理 LibreTV 兼容的公开源配置。仓库仅含公开链接、格式转换与更新脚本，不存储影视或音频文件、访问密码、API 密钥或个人观看记录。

## 直接订阅

在 LibreTV 的「设置 → 源管理 → 数据源订阅」添加：

```
https://raw.githubusercontent.com/notoccupy2023-design/pingu-libretv-sources/main/libretv-sources.json
```

国内网络如果无法访问 GitHub raw，可使用 jsDelivr 分支地址（有缓存，更新非实时）：

```
https://cdn.jsdelivr.net/gh/notoccupy2023-design/pingu-libretv-sources@main/libretv-sources.json
```

## 管理

- `upstreams.json`：启用/停用已审阅的公开上游（只取 main 分支配置），以及手工直播列表。尚未采用的 hebijunge CMS JSON 入口列为候选，默认关闭。
- `libretv-sources.json`：生成的 LibreTV SourceList，按规范化接口地址去重，仅保留兼容字段。
- `status.json`：上次成功同步时间与数量。
- `sync_sources.py`：只拉取配置 JSON，验证格式、过滤疑似带凭据或非公网链接，合并去重。不请求影视或音乐文件，也不执行第三方脚本。
- GitHub Actions：计划每天北京时间 10:42 更新（实际启动时间可能延迟）；也可手动触发。任一上游拉取或校验失败时，保留上次成功版本。


## 手动录入来源（2026-12-29）

以下接口单独列入 `upstreams.json` 的 `manualVodSources`，暂作为来源记录；独立发布需将 `enabled` 设为 `true`，届时即使上游清单删除同一地址也会保留，重复接口按地址合并。原始发布方未独立核实，不将其标注为已授权片源。

| 名称 | 原始 API 地址 | 本次验证 |
| --- | --- | --- |
| 喵派对 | `https://api2-4k-movie.miaoparty.com/api.php/provide/vod` | 目录、搜索、播放地址字段正常 |
| 巨量资源 | `https://api.juliang.live/api/provide/vod` | 目录、搜索、播放地址字段正常 |
| 新4K采集 | `http://cmsyun2.qijiyun.vip/api.php/provide/vod` | 目录、片库内标题搜索正常（片库较小） |

验证仅涉及公开 API 返回的元数据，不代表实际播放成功或达到 4K。

## 上游

- [rss1126/libretv-sources](https://github.com/rss1126/libretv-sources)
- [WDXwang/maccms-source-checker](https://github.com/WDXwang/maccms-source-checker)
- [IPTV-org](https://github.com/iptv-org/iptv)
- 备选：[hebijunge/tvbox-config](https://github.com/hebijunge/tvbox-config)（CMS JSON 兼容子集）

仅提供配置管理工具，不验证任何第三方内容的播放成功率、著作权许可或合法性。请仅访问有权观看的内容，尊重版权。
