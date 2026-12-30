# What the demo measures

[Video](https://youtu.be/WuL_iLqf1lo) · [153 turns of input counts](turns.csv) · [Back to the project](README.md)

The video covers experiments on different builds. No number below is a guarantee for another machine, model, corpus or project. The downloadable software is 3.19.0.

## 02:11 · Finding local evidence in Chinese

Version 3.19.0 searched three separate collections of 3,000 synthetic Chinese records. Each collection had 90 previously unseen questions without record IDs. Of the 270 questions, 180 targeted longer records of 561–634 characters. This was a held-out test using one generator across all three rounds. Level 3 was used for PixelContext. Measurements cover first-pass queries after loading, excluding network and model time.

| Local implementation | Median lookup | First passage contains evidence | Evidence in top six |
| --- | ---: | ---: | ---: |
| PixelContext 3.19.0, native acceleration | 3.363 ms | 134/270 | 191/270 |
| SQLite FTS5 baseline | 44.934 ms | 63/270 | 80/270 |
| Single plain-text scan | 267.764 ms | 57/270 | 79/270 |

The 3.19.0 P95 was 5.652 ms. 231 of 270 queries took less than 5 ms. Average startup through the first query took about 8.36 seconds. The implementations differ in preloading, indexing and ranking. These timings cannot isolate the contribution of the pixel format. The Python fallback may be slower.

An independent rules-based answer extractor got 84/270 short answers exactly right. In 107 cases it failed despite the correct evidence being present. Similar events and excerpts ending too early remain important failure modes. These results do not measure GPT answer quality.

Across all three collections, the input bodies occupied 10.46 MiB in UTF-8 and the pixel payload occupied 8.88 MiB. The full indexed stores occupied 40.625 MiB. Account for indexes when planning disk usage.

## 02:29 · Cumulative model input in English

A separate v3.13.3 experiment had 53 document turns and 100 questions. The input totals include cached tokens. The continuous baseline compacted naturally on turn 101. The largest cumulative ratio was 7.85× at turn 100.

| Over 153 turns | Continuous chat | With PixelContext | Reduction |
| --- | ---: | ---: | ---: |
| Total input tokens | 21,718,423 | 2,889,906 | 86.69% |
| Uncached input tokens | 522,092 | 365,049 | 30.08% |

In the question phase alone the continuous chat used 8,527 uncached input tokens and the plugin used 25,526. Cache behavior matters. This comparison measures input, not output tokens, money or energy.

## 03:17 · Accuracy after a reset

Strict full answers on the same 100 questions were correct 97 times in the continuous chat, 91 times with PixelContext and 32 times with planned chat resets and no plugin. The advantage here was continuity across sessions. A separate small v3.8.4 check after compaction found 17/18 early detail fields with the plugin versus 1/18 without it.

On a different short-task test with v3.1.1, the baseline answered 158/160 correctly versus 154/160 with the plugin. Uncached input increased by 3.07% with the plugin. For a short task that fits in one conversation, try the native conversation first.

## 01:19 · Shakespeare

The [Project Gutenberg text of Shakespeare's works](https://www.gutenberg.org/ebooks/100) used 5,638,481 bytes in the demo. The earlier English PXF1 PNG used 2,802,244 bytes and decoded byte-for-byte. That figure includes PNG compression and excludes the shared codebook and indexes. The current library uses PXB1 binary storage. The video frames are illustrations and cannot be decoded as the original PNG.
