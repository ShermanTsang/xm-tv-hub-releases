# 发布说明

本仓库是 小满影仓 的官方构建产物与更新清单仓库，只存放发布资产，应用源码不在本仓库。完整介绍与界面演示见[官网首页](https://xm-tv-hub.ichaseu.com/)。

## 发布资产

正式发布由应用仓库的 `.github/workflows/android-release.yml` 在 `v*` tag 上构建、签名并上传，按以下约定包含：

| 资产 | 说明 |
| --- | --- |
| `tv-hub-<version>-arm64-v8a.apk` | 64 位 Android 8+ 安装包（modern） |
| `tv-hub-<version>-armeabi-v7a.apk` | 32 位 Android 8+ 安装包（modern） |
| `tv-hub-<version>-arm64-v8a-legacy.apk` | 64 位 Android 6/7 兼容包（legacy，不含 Python/Node） |
| `tv-hub-<version>-armeabi-v7a-legacy.apk` | 32 位 Android 6/7 兼容包（legacy，不含 Python/Node） |
| `manifest.json` | 版本、渠道、ABI、文件大小与 SHA-256 清单 |
| `manifest.json.sig` | 对 `manifest.json` 原始字节的 Ed25519 签名 |

- 每个发布同时提供 modern 与 legacy 两种包；Android 8+ 使用不带 `-legacy` 的包，Android 6/7 使用带 `-legacy` 的包。
- `manifest.json` 中的 `package_type` 分别为 `apk`（modern）与 `apk-legacy`（legacy）。

- `manifest.json.sig` 是 64 字节原始签名，不是 Base64。
- 同一 tag 的资产不可变；需要修复时请发布新版本，不要覆盖旧 tag。
- 不要手工上传或覆盖同名资产。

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

Android 客户端下载后校验 `size_bytes` 与 `sha256`，失败时自动换源，通过后交给系统安装程序；桌面端打开已验证的安装包，iOS 仅保留外链。手工发布缺少校验信息的制品只提供外链。请只从本仓库的 Release 页面获取安装包。

## 校验

```bash
# Linux
sha256sum tv-hub-<version>-arm64-v8a.apk

# macOS
shasum -a 256 tv-hub-<version>-arm64-v8a.apk
```

- 签名覆盖 manifest 的原始字节；重新序列化 JSON 会导致验签失败。
- 中台只接受 `signing_key_id` 在可信 keyset 中的清单；签名错误、tag 移动、大小或摘要不一致都会被隔离。

## 已知占位发布

`v0.1.0-test.1` 是统一更新链路的验证 fixture：其 APK 是 64 KiB 占位文件，不是可安装包，且只包含 arm64。请勿下载安装；可安装版本请使用更新的 Release。
