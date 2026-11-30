---
title: "Pizzlies: the most lightweight dataframe you've never heard of!"
published: November 30, 2026
authors: [marco-gorelli]
description: "Extremely lightweight, no dependencies, no compiled code, and Polars' expressive API"
category: [PyData ecosystem]
featuredImage:
  src: /posts/introducing-pizzlies/featured.jpg
  alt: 'Watercolour illustration of a brown-and-white pizzly bear soaring through a blue sky over an Arctic landscape, while a polar bear cub watches from the ice below'
hero:
  imageSrc: /posts/introducing-pizzlies/hero.jpg
  imageAlt: 'Watercolour illustration of a brown-and-white pizzly bear soaring through a blue sky over an Arctic landscape, while a polar bear cub watches from the ice below'
---

I know the feeling: you need to analyse a few hundred thousand rows of data and do some simple grouped aggregations. If you were working locally, you'd pull in pandas/Polars/DuckDB, and analyse it with no issue. Suppose you're working in the cloud however, and it's paramount that you keep environment size and import times minimal: AWS Lambda, for example, caps a function and its layers at 250 MB unzipped, and pandas plus PyArrow alone already exceed that. Do you really need a compiled dataframe library, or is Python enough?

Enter Pizzlies: a pure-Python dataframe library with a 0.6 MB wheel (about 90× smaller than Polars' or PyArrow's) which also imports a lot faster than Polars or pandas. The trade-off is speed: on the TPC-H benchmarks it's about 3× slower than pandas and 20× slower than lazy Polars, but for small data in constrained environments that's often a price worth paying.

## Pizzlies: a featherweight dataframe library

In short:

- No dependencies other than Narwhals (itself pure Python).
- No compiled code. If you have Python, you can have Pizzlies.
- Familiar: just use (a subset of) Polars' API.

Here's a quick example of what you can do once you've installed it (`pip install pizzlies` - it'll be super-quick). The source code lives in the [Narwhals repository](https://github.com/narwhals-dev/narwhals/tree/main/packages/pizzlies).

```py
>>> import pizzlies as pz
>>> df = pz.from_dict({'a': [1,2,3], 'b': [4,4,6]})
>>> df.group_by('b').agg(a_mean = pz.col('a').mean())
┌──────────────────┐
|Narwhals DataFrame|
|------------------|
| shape: (2, 2)    |
| ┌─────┬────────┐ |
| │ b   ┆ a_mean │ |
| │ --- ┆ ---    │ |
| │ i64 ┆ f64    │ |
| ╞═════╪════════╡ |
| │ 4   ┆ 1.5    │ |
| │ 6   ┆ 3.0    │ |
| └─────┴────────┘ |
└──────────────────┘
```

Note that the output shows "Narwhals DataFrame". That's because Pizzlies is implemented as a [Narwhals plugin](https://narwhals-dev.github.io/narwhals/extending/#creating-a-plugin).

This also means that plain dicts become valid inputs to `nw.from_native`, so if you write your code with Narwhals, switching to a different backend once your data outgrows Pizzlies is a one-line change:

```diff
- df = nw.from_native({'a': [1,2,3], 'b': [4,4,6]})
+ df = nw.from_native(pl.DataFrame({'a': [1,2,3], 'b': [4,4,6]}))
  df.group_by('b').agg(a_mean = nw.col('a').mean())
```

## Show me the benchmarks!

Everyone loves benchmarks, so alright, here's a few.

All numbers below were measured with Python 3.13 on Linux x86-64 (AMD Ryzen AI 9 465), with Pizzlies 0.2.0 and Narwhals 2.30.0 (both built from the [Narwhals main branch](https://github.com/narwhals-dev/narwhals/commit/fef6010)), Polars 2.2.0, pandas 3.1.1, PyArrow 26.0.1 and DuckDB 2.0.1. Your hardware will give different numbers, so measure your own workload.

### Size and import time

Installed size is how much space each library takes up once installed, including its required dependencies (Narwhals for Pizzlies; NumPy, python-dateutil and tzdata for pandas; polars-runtime-32 for Polars). Wheel size is what you download when you `pip install`, so it's what you pay for in network transfer and installation time. Import time matters most for serverless cold starts and CLIs, where you pay it on every invocation; each number is the median of 100 imports, each in a fresh interpreter.

![Three bar charts comparing Pizzlies, DuckDB, pandas, PyArrow and Polars. Installed size including dependencies: Pizzlies 2.6 MB, DuckDB 70 MB, pandas 97 MB, PyArrow 171 MB, Polars 176 MB. Wheel size: Pizzlies 0.6 MB, DuckDB 25 MB, pandas 28 MB, PyArrow 55 MB, Polars 53 MB. Import time: Pizzlies 30 ms, DuckDB 82 ms, pandas 322 ms, PyArrow 35 ms, Polars 132 ms](/posts/introducing-pizzlies/footprint.svg)

The compiled libraries' wheels are platform-specific (the numbers above are for manylinux x86-64), whereas Pizzlies and Narwhals ship a single `py3-none-any` wheel which works everywhere. If there's no wheel for your platform (a brand-new Python release, say, or Pyodide), the compiled libraries need a Rust or C++ toolchain and can take tens of minutes to build, whereas Pizzlies has nothing to build at all.

### Speed: TPC-H queries

[TPC-H](https://www.tpc.org/tpch/) is an industry-standard benchmark of 22 business-style queries (joins, filters, grouped aggregations) over a set of sales tables. For whatever reason it's become the go-to way to compare dataframe libraries, so we'll use it here too. It doesn't capture everything data scientists do (there are no window functions, for example), but it gives a rough idea of performance.

We ran the [Narwhals TPC-H queries](https://github.com/narwhals-dev/narwhals/tree/main/tpch) at scale factor 0.1, where the largest table (`lineitem`) has about 600,000 rows. Each library ran the exact same Narwhals code, and we checked every result against the reference answers. Timings are end to end, including reading the Parquet files: eager runs use `read_parquet` and then run the query, lazy runs use `scan_parquet`, run the query, and `collect`. Each timing is the median of 5 runs, and Pizzlies got all 22 queries right, both eagerly and lazily.

![Bar chart of total time for all 22 TPC-H queries, including reading Parquet: Polars (lazy) 0.62 s, Polars (eager) 2.9 s, pandas 3.7 s, Pizzlies (lazy) 12.2 s, Pizzlies (eager) 28.5 s](/posts/introducing-pizzlies/tpch.svg)

Pizzlies' lazy mode helps a lot: since it only decodes the columns a query needs, it's more than twice as fast as its eager mode, and every single query finishes in under 1.3 seconds. If you're only analysing a few hundred thousand rows of data in a cloud function, that may well be fast enough, and you'll have saved over 170 MB of dependencies.

Pizzlies reads Parquet with its own pure-Python reader. Zstd compression (Polars' default, and what these files use) needs Python 3.14+, or `pip install 'pizzlies[zstd]'` on older versions.

## Why "Pizzlies"?

The Pizzly is a hybrid between grizzly bears and polar bears. It looks a bit like a polar bear, but is lighter. It also sounds kind of funny, which can only be a good thing.

## When NOT to use it

If package size and compiled code aren't an issue for you, and you're more concerned about speed and memory usage, then Polars or DuckDB would almost certainly be a better choice. Furthermore, whilst the [Pizzlies/Narwhals API](https://narwhals-dev.github.io/narwhals/api-reference/) covers the fundamental parts of the Polars API, it doesn't - and will never - cover everything. If you need a performant and fully-fledged dataframe, then Pizzlies likely isn't it.

## Try it out

Give it a go with `pip install pizzlies`, and if you find a bug or a missing feature, please [open an issue or pull request](https://github.com/narwhals-dev/narwhals) in the Narwhals repository.

## Acknowledgements

Thank you to [Francesco Bruzzesi](https://github.com/FBruzzesi) for having laid the groundwork for this to happen, and to Quansight Labs for some open source time.
