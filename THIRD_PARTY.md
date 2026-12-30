# Third-party material

The project license covers the original PixelContext code and content. The following third-party material retains its original terms. The bundled notices form part of this distribution.

* [jieba 0.42.1](https://github.com/fxsjy/jieba/tree/v0.42.1) supplies the first 32,270 filtered Chinese word forms in `Runtime/zhterms314.py`. See the [MIT license and extraction notes](notices/jieba-0.42.1-LICENSE.txt).
* The frozen character vocabulary in `Runtime/Character/data/tables-v1.json` incorporates data derived from [Unicode CLDR 47](https://cldr.unicode.org/index/downloads/cldr-47) and [franc-all 7.2.0](https://github.com/wooorm/franc), together with project-specific entries. See the [Unicode license](notices/Unicode-3.0.txt) and [franc MIT license](notices/franc-MIT.txt). Retain these notices with the related vocabulary in `Runtime/fixed_registry_v1.json` as well.

Python, Tk and Pillow are installed separately. Zig is optional and needed only for rebuilding the two native accelerators. No Python distribution, third-party Python package, tokenizer model, compiler or model weights are included.
