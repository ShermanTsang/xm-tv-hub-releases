# XM-TV-Hub Releases

XM-TV-Hub（小满影仓）的官方构建产物与更新清单仓库。这里只存放发布资产，应用源码不在本仓库。

- 官网：https://xm-tv-hub.ichaseu.com/
- 发布列表：https://github.com/ShermanTsang/xm-tv-hub-releases/releases
- 应用源码：`ShermanTsang/xm-tv-hub`（私有）

> 当前只发布 Android 产物；桌面与 iOS 尚未接入本仓库。

## 发布内容

正式发布按以下约定上传：

| 资产 | 说明 |
| --- | --- |
| `tv-hub-<version>-arm64-v8a.apk` | 64 位 Android 安装包 |
| `tv-hub-<version>-armeabi-v7a.apk` | 32 位 Android 安装包 |
| `manifest.json` | 版本、渠道、ABI、文件大小与 SHA-256 清单 |
| `manifest.json.sig` | 对 `manifest.json` 原始字节的 Ed25519 签名 |

`manifest.json.sig` 是 64 字节原始签名，不是 Base64。发布流程约定由应用仓库的 `.github/workflows/android-release.yml` 在 `v*` tag 上构建、签名并上传；不要手工上传或覆盖同名资产。

## 渠道

| 渠道 | GitHub Release | 客户端 |
| --- | --- | --- |
| `stable` | 正式发布，非 prerelease | 默认渠道 |
| `beta` | prerelease | 需要 beta 构建 |
| `dev` / `internal` | prerelease | 需要对应构建 |

`version_code` 是判断更新的唯一依据，同一 `platform + arch + channel` 下必须递增；版本名只用于展示。

## 客户端如何获取更新

客户端在启动时以及「设置 → 关于 → 检查更新」时请求：

```http
GET https://walnut.ichaseu.com/portal/versions/check
X-App-Code: xm-tv-hub
```

查询参数包含 `platform`、`arch`、`package_type`、`version_code`、`release_channel` 和 `locale`。服务端返回：

- 最新版本与发布说明；
- 与当前平台、架构匹配的制品列表；
- 每个制品的下载源：Cloudflare R2 镜像优先，GitHub Release 直链兜底。

客户端只打开下载链接，不代替用户下载、校验或安装。请只从本仓库的 Release 页面获取安装包；官网用于项目介绍。

## 校验

```bash
# Linux
sha256sum tv-hub-<version>-arm64-v8a.apk

# macOS
shasum -a 256 tv-hub-<version>-arm64-v8a.apk
```

- 签名覆盖 manifest 的原始字节；重新序列化 JSON 会导致验签失败。
- 中台只接受 `signing_key_id` 在可信 keyset 中的清单；签名错误、tag 移动、大小或摘要不一致都会被隔离。
- 同一 tag 的资产不可变；需要修复时请发布新版本，不要覆盖旧 tag。

## 当前状态

- 唯一发布 `v0.1.0-test.1` 是统一更新链路的验证 fixture：其 APK 是 64 KiB 占位文件，不是可安装包，且只包含 arm64。请勿下载安装。
- 正式发布尚未产生。首个真实发布应同时包含 arm64 与 armv7，并在中台 `/portal/versions/check` 验证可见后，再对默认渠道开放。

## 相关链接

- 官网：https://xm-tv-hub.ichaseu.com/
- 发布列表：https://github.com/ShermanTsang/xm-tv-hub-releases/releases
- 应用源码（私有）：`ShermanTsang/xm-tv-hub`
