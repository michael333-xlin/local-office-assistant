# Vendored libraries · 随仓库附带的第三方库

These pure-Python libraries are bundled so PDF upload works without `pip install`.

以下纯 Python 库随仓库附带，部署时无需额外安装即可读取 PDF。

| Library · 库 | Version · 版本 | License · 许可证 | Purpose · 用途 |
|---|---|---|---|
| [pypdf](https://github.com/py-pdf/pypdf) | 5.9.0 | BSD-3-Clause, see [licenses/pypdf-LICENSE.txt](licenses/pypdf-LICENSE.txt) | PDF text extraction · 提取 PDF 文字 |
| [typing_extensions](https://github.com/python/typing_extensions) | 4.13.2 | PSF-2.0, see [licenses/typing_extensions-LICENSE.txt](licenses/typing_extensions-LICENSE.txt) | Required by pypdf on Python < 3.11 · pypdf 在 Python 3.11 以下需要 |

Both are the last releases that support Python 3.8. Files are unmodified copies from the official PyPI wheels.

两者均为仍支持 Python 3.8 的最后版本，文件为 PyPI 官方发布包的原样拷贝。
