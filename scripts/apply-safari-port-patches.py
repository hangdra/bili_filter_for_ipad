#!/usr/bin/env python3
"""Apply the Safari/iPad patches that must survive a sync from Chrome.

The sync script copies background.js and options.js from the Chrome extension
checkout. Those files are written for Chrome, so two Safari-specific changes are
re-applied after every copy:

* background.js accepts extension pages served over safari-web-extension:// by
  comparing against chrome.runtime.getURL('') rather than the hardcoded
  chrome-extension:// URL.
* options.js exports CSV through the iOS share sheet (so it can be saved to
  Files) on iPad/iPhone, keeps the download path everywhere else, and includes
  the underlying error message in the failure toast.

Usage:
  scripts/apply-safari-port-patches.py [project-root]
"""

import sys
from pathlib import Path


OLD_BACKGROUND_FUNCTION = r'''function isExtensionPage(sender) {
  try {
    return Boolean(sender)
      && sender.id === chrome.runtime.id
      && typeof sender.url === 'string'
      && sender.url.startsWith('chrome-extension://' + chrome.runtime.id + '/');
  } catch (error) {
    return false;
  }
}
'''

NEW_BACKGROUND_FUNCTION = r'''function isExtensionPage(sender) {
  try {
    if (!sender || sender.id !== chrome.runtime.id || typeof sender.url !== 'string') {
      return false;
    }
    // Chrome serves extension pages from chrome-extension:// and Safari serves
    // them from safari-web-extension://. Ask the runtime for this extension's
    // own base URL instead of hardcoding either protocol.
    const extensionRoot = chrome.runtime.getURL('').replace(/\/+$/, '') + '/';
    return sender.url.startsWith(extensionRoot);
  } catch (error) {
    return false;
  }
}
'''

OLD_OPTIONS_EXPORT = r'''  async function exportHistoryData() {
    try {
      // Persist legacy samples' scrape time before formatting, so history that
      // had no timestamp gets one stable "now" instead of shifting on every
      // export.
      const prepared = await request({ type: 'prepareVideoSampleExport' });
      if (prepared.state) state = SF.normalizeState(prepared.state);
      const result = await chrome.storage.local.get(SF.VIDEO_SAMPLES_KEY);
      const now = Date.now();
      const exported = SF.formatHistoryCsv(
        result[SF.VIDEO_SAMPLES_KEY],
        now,
        now,
        state.retentionDays
      );
      if (!exported.count) {
        showToast('暂无可导出的历史样本', 'info');
        return;
      }
      const blob = new Blob(['\ufeff' + exported.csv], { type: 'text/csv;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = 'bili-filter-history-' + exported.exportTime.replace(/[^0-9]/g, '') + '.csv';
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      showToast('已导出 ' + SF.formatNumber(exported.count) + ' 条样本');
    } catch (error) {
      showToast('导出失败，请重试', 'error');
    }
  }
'''

NEW_OPTIONS_EXPORT = r'''  function isAppleMobileDevice() {
    return /iPad|iPhone|iPod/.test(navigator.userAgent)
      || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  }

  function describeExportError(error) {
    if (!error) return '未知错误';
    return error.message || error.name || String(error);
  }

  async function exportHistoryData() {
    try {
      // Persist legacy samples' scrape time before formatting, so history that
      // had no timestamp gets one stable "now" instead of shifting on every
      // export.
      const prepared = await request({ type: 'prepareVideoSampleExport' });
      if (prepared.state) state = SF.normalizeState(prepared.state);
      const result = await chrome.storage.local.get(SF.VIDEO_SAMPLES_KEY);
      const now = Date.now();
      const exported = SF.formatHistoryCsv(
        result[SF.VIDEO_SAMPLES_KEY],
        now,
        now,
        state.retentionDays
      );
      if (!exported.count) {
        showToast('暂无可导出的历史样本', 'info');
        return;
      }
      const filename = 'bili-filter-history-' + exported.exportTime.replace(/[^0-9]/g, '') + '.csv';
      // iPad/iPhone: use the system share sheet so the CSV can be saved to
      // "Files". Desktop browsers keep the original download link below.
      if (isAppleMobileDevice()
        && typeof navigator.share === 'function'
        && typeof navigator.canShare === 'function') {
        try {
          const file = new File(['\ufeff' + exported.csv], filename, { type: 'text/csv' });
          if (navigator.canShare({ files: [file] })) {
            await navigator.share({ files: [file], title: filename });
            showToast('已导出 ' + SF.formatNumber(exported.count) + ' 条样本');
            return;
          }
        } catch (error) {
          // Cancelling the share sheet is not an export failure.
          if (error && error.name === 'AbortError') return;
          throw error;
        }
      }
      const blob = new Blob(['\ufeff' + exported.csv], { type: 'text/csv;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = filename;
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
      showToast('已导出 ' + SF.formatNumber(exported.count) + ' 条样本');
    } catch (error) {
      console.error('导出历史样本失败', error);
      showToast('导出失败：' + describeExportError(error), 'error');
    }
  }
'''


def read_source(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError as error:
        raise SystemExit(f"无法读取 {path}：{error}")


def has_native_csv_share(source):
    # The Chrome source may already support Safari. Check the export path
    # independently of the storage backend and the surrounding UI text.
    _, start, body = source.partition("async function exportHistoryData() {")
    if not start:
        return False
    body = body.split("\n  }", 1)[0]
    return "function isAppleMobileDevice()" in source and all(
        token in body for token in (
            "isAppleMobileDevice()", "new File(", "navigator.canShare(",
            "navigator.share(", "files: [file]", "new Blob(", "link.download"
        )
    )


def main():
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent
    background_path = root / "background.js"
    options_path = root / "options.js"

    background = read_source(background_path)
    options = read_source(options_path)

    if NEW_BACKGROUND_FUNCTION in background:
        print("  background.js：已包含 Safari 来源校验补丁")
    elif OLD_BACKGROUND_FUNCTION in background:
        background = background.replace(OLD_BACKGROUND_FUNCTION, NEW_BACKGROUND_FUNCTION, 1)
        print("  background.js：来源校验改用 chrome.runtime.getURL('')")
    else:
        raise SystemExit(
            "无法为 background.js 应用 Safari 来源校验补丁：未找到预期的 isExtensionPage 实现。\n"
            "Chrome 扩展源码可能已改动，请更新 scripts/apply-safari-port-patches.py 后重试。"
        )

    if NEW_OPTIONS_EXPORT in options or has_native_csv_share(options):
        print("  options.js：已包含 iPad/iPhone 系统分享导出补丁")
    elif OLD_OPTIONS_EXPORT in options:
        options = options.replace(OLD_OPTIONS_EXPORT, NEW_OPTIONS_EXPORT, 1)
        print("  options.js：iPad/iPhone 优先使用系统分享面板导出 CSV")
    else:
        raise SystemExit(
            "无法为 options.js 应用 Safari 系统分享导出补丁：未找到预期的 exportHistoryData 实现。\n"
            "Chrome 扩展源码可能已改动，请更新 scripts/apply-safari-port-patches.py 后重试。"
        )

    # Write only after both files patch successfully, so a failed patch does not
    # leave a half-patched extension behind.
    background_path.write_text(background, encoding="utf-8")
    options_path.write_text(options, encoding="utf-8")
    print("  Safari/iPad 导出导入兼容补丁已就绪。")


if __name__ == "__main__":
    main()
