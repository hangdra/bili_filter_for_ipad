# B站过滤器 · iPad Safari

本仓库维护 iPad 宿主 App、Safari 扩展工程、兼容补丁和安装脚本。视频过滤逻辑和页面资源由 [Chrome 源项目](https://github.com/hangdra/bili_filter) 提供。两个项目都准备好后，日常更新只需在本仓库根目录运行一条命令。

```bash
./scripts/sync-from-chrome-and-push.sh
```

脚本从本机目录复制源码，适配 Safari、检查权限、连接 iPad、构建并安装。它不会自动拉取 Git 更新，也不会向 GitHub 推送代码。

## 在另一台 Mac 上首次配置

### 1. 准备两个项目

把本仓库克隆为 `bili_filter_for_ipad`，再在它的上一级目录取得 Chrome 源码。默认目录布局如下。

```text
Code/
├── bili_filter/
│   ├── manifest.json
│   ├── sample-db.js
│   └── ...
└── bili_filter_for_ipad/
    ├── scripts/
    └── safari-project/
```

如果当前目录是刚克隆的本仓库，可以这样准备同级源码目录。

```bash
git clone https://github.com/hangdra/bili_filter.git ../bili_filter
test -f ../bili_filter/sample-db.js || echo '请切换到包含 sample-db.js 的 Chrome 源码版本'
```

已有源码时无需重复克隆。若两个项目不在同一个父目录，可在终端配置 `export CHROME_EXT_SOURCE="$HOME/Code/bili_filter"`，路径指向包含完整扩展源码的目录。更新插件前，先在 Chrome 源项目中取得需要的版本。

### 2. 检查开发环境

安装完整 Xcode 和 iOS 平台支持，首次打开 Xcode 完成组件安装。脚本还使用 Git、Bash 和 Python 3。可用以下命令检查当前环境。

```bash
xcode-select -p
xcodebuild -version
xcrun --find devicectl
xcrun --sdk iphoneos --show-sdk-version
python3 --version
git --version
```

本机验证环境为 macOS 26.6.2、Xcode 27.3 和 Python 3.12.0。工程使用 `BiliFilter.xcodeproj/project.xcproj`，建议优先使用相同版本的 Xcode。若命令行选中的是独立 Command Line Tools，请在 Xcode 的 Settings → Locations 中选择完整 Xcode。宿主 App 的部署目标为 iOS 17.0，定时任务建议使用 iPadOS 18.4 或更高版本。

### 3. 恢复扩展资源并配置签名

在本仓库根目录运行以下命令。首次同步会补齐 Xcode 引用的扩展资源，无需重新生成工程。

```bash
./scripts/sync-from-chrome-and-push.sh --sync-only
open safari-project/BiliFilter/BiliFilter.xcodeproj
```

在 Xcode 中登录 Apple 开发账号，检查 `BiliFilter` 和 `BiliFilter Extension` 两个 Target 的 Signing & Capabilities。工程已保存原开发团队的 Team ID 和 Bundle ID。使用同一团队时请确认本机已取得可用的开发签名。

使用其他团队时，给两个 Target 选择自己的 Team，启用自动签名，并换成自己可用的 Bundle ID。例如宿主使用 `com.example.bilifilter.ipad`，扩展使用 `com.example.bilifilter.ipad.Extension`。同时在运行脚本的终端设置 `export APP_BUNDLE_ID=com.example.bilifilter.ipad`，确保安装后启动正确的 App。这个变量只影响启动命令，工程的签名和标识符仍需在 Xcode 中设置。提交前检查工程差异，避免误提交个人签名设置。

### 4. 安装到 iPad

用数据线连接并解锁 iPad，信任这台 Mac，按设备提示启用开发者模式。首次使用可先在 Xcode 中选择 iPad 并运行一次，确认签名及设备配对正常。之后执行文首命令即可。首次安装后，在 iPad 的 Safari 扩展设置中启用 BiliFilter，并允许访问 B 站。

## 仓库边界与验证

- Git 保存 Xcode 工程、共享方案、Swift、Info.plist、原生资源、脚本、文档和测试。新增文件默认可以提交。原生宿主的 `Resources` 必须保留。
- Git 忽略根目录的 Chrome 扩展副本、`safari-build/`、扩展 Target 的 `Resources/`、构建输出、个人工作区和签名材料。若同步清单新增文件，应同时更新 `.gitignore`。
- 仅验证同步可使用 `--sync-only`。安装 Node.js 后可运行 `node --test tests/safari-sync.test.js` 检查补丁与打包清单。正常安装无需 Node.js。
