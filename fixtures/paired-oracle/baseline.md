# Profile 9 baseline

Both gates ran on the release 0.2.0 core on macOS arm64. The normal
gate passed in 133.1 s wall time (131.5 s in the report). The largest
stages were package 41.9 s, preparation 34.7 s, native controls 29.0 s
and SI stage 21.2 s. A sanitizer run stopped after 161.8 s because new
oracle files appeared during the SI campaign. The unchanged release
checkout passed the full sanitizer gate in 273.5 s reported time.
Native controls took 148.2 s, preparation 37.9 s, SI stage 24.1 s and
build 19.9 s. Keep the existing campaigns and measure the new tests
independently. Run them with a stable source tree.

The [limits](bounds.json) use a three-run prototype of 100 machine
lifetimes per lane. The 8,309 vectors require batching to avoid paying
for full RAM initialization on each case. Gate the added work by test
group and keep historical cost misses, the Deck limitation and closed
audio sitting intact. These measurements cover host execution only.
