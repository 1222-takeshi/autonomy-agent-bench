# Benchmark run records / 実行記録

構成ごとに実行時の判定を記録しています。正式な比較の公開には、採点境界と再現性の検証が必要です。ホスト実行と初期試行は参考値、セットアップとファイル操作専用アダプターの結果は動作確認用です。

These summaries record observed outcomes by configuration. The runner must validate the scoring boundary and reproducibility before a model comparison is published.

Run totals count saved terminal records, including infrastructure failures. The tests column is passed / total for all tests in the grader record. Grader-only counts use the required suites when their recorded size matches the expected grader-test count. Cache-read tokens come from the matching client result event when available. The SHA-256 identifies the original run manifest. The [runner documentation](runner.md#実行記録) describes the original records.

テストの分数は合格件数／総件数です。採点専用テストは、必須スイートの件数が事前定義と一致した場合に掲載しています。キャッシュ読取はクライアントの最終結果を参照し、SHA-256 は元の実行マニフェストを指します。

October includes exploratory runs and host-client runs. The December Codex CLI ran on the host with a different tool setup and could access grading inputs. Its observed pass outcomes are reference only. The file-only adapter runs ended without changes. The discarded attempts are setup diagnostics. Their recorded failures are excluded from the October run totals for the working configuration. The Docker runs use separate configurations, and the December Docker runs have one attempt per case. Treat these records as run history.

## haiku-oct

**Claude Haiku 5.5** · 2026-10 · Claude Code (host).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 96.49713835500006 | 12 | 11 | 24 | 9649 | 410064 | 53153d8153fe2125710ec6f4ff9ba3b22e786f65d9ea72e06187e5481c16fdc9 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 113.80757078100578 | 14 | 13 | 28 | 11812 | 535846 | 05ec5ad39a05127f7ca70faae70b8b9349632bfab7a2a1234b0d147d68b138e3 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 92.60898209900188 | 12 | 11 | 24 | 9697 | 435224 | b99aee7fc452d53e24537381a8bbdbf5a6e15c548c033dc443d832bb59c1475a |
| ALG-002 | pass | graded | 130/130 | 11/11 | 232.7567860699928 | 23 | 22 | 40 | 19324 | 1024820 | ecc87e466cb2921c205bb91a4639fa1aa1d233d5f79f1fdfb57265b1f65ce072 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 209.8353537029907 | 26 | 25 | 46 | 22591 | 1366947 | a2adf03d01cd76ddd36a545318e62c0bd4d9fa24ce4652a8c9da1e3e45258d17 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 231.0411277349922 | 18 | 17 | 34 | 19927 | 983308 | 4ce5505299edae4ad400dfa3403558ea66ba56b92759741d5d12ca84e2c7dd77 |
| INT-001 | pass | graded | 39/39 | 16/16 | 172.65332155999204 | 18 | 17 | 30 | 13672 | 739116 | 447a56e67c10335e09e29fbbba101d0f4ddc4b1e822e97f50fdb924b68726575 |
| INT-001 | pass | graded | 39/39 | 16/16 | 195.90131394700438 | 25 | 24 | 44 | 17735 | 1092785 | 18b09a4475b2895ab692f085e1c53d72869bdd5ca3add989213e1e1727d19bf5 |
| INT-001 | pass | graded | 40/40 | 16/16 | 173.6934203540004 | 17 | 16 | 32 | 17779 | 786870 | c0ada122c40afc1b86db99e0102f6d15c9de0abe410460016dc1f92336082174 |
| FEAT-001 | pass | graded | 151/151 | 18/18 | 512.1306596490031 | 28 | 26 | 46 | 53215 | 1759777 | 6db72e7f263dbcc316072c24cfa2b579666df212c7650f65d773b2824d112a05 |
| FEAT-001 | pass | graded | 156/156 | 18/18 | 346.3283870029991 | 37 | 35 | 48 | 52320 | 1685285 | 2823d1feace00ff2709bce504ce690e8edf5288f4d3dd49743e7d48b694a66a6 |
| FEAT-001 | pass | graded | 155/155 | 18/18 | 363.1798824540019 | 31 | 29 | 40 | 57511 | 1474750 | 72b17bab6ce65f3333f420180f13bee67d2dae47484ad8d88800de94607122d2 |

## sonnet-oct

**Claude Sonnet 5.5** · 2026-10 · Claude Code (host).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 90.423234796006 | 15 | 14 | 18 | 5615 | 263951 | f42896c48368d05c94819c32bae1af15cd25625be988c54338c1e16f5fba9fd0 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 110.22635557600006 | 18 | 17 | 26 | 7923 | 455839 | f1a107895502651e66ef6f4a2a15738b0a69f0f25ee7c7496270ef69f7d72aa5 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 89.09603286199854 | 12 | 11 | 20 | 5169 | 314631 | 0ff288d4f9b2e1fa3ebb4625622d2fa9b745b2276af175007c5715597f1a5776 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 145.74728863900236 | 14 | 13 | 20 | 5980 | 403600 | 9e84c3a0cd883e425ecb3dbc91d7627b19268d8fd0b71a39b3422ebf6a265189 |
| ALG-002 | pass | graded | 131/131 | 11/11 | 206.58520667800622 | 13 | 12 | 20 | 6995 | 400994 | 1c98eed08cc490c1d72e61eac2031ca751614905487cc98fe7059691629898cb |
| ALG-002 | pass | graded | 130/130 | 11/11 | 240.71394699098892 | 17 | 16 | 28 | 6602 | 548340 | ad1c36768296cb4af946a68bca190e129f82862396fc3e9b9ff0bd2ba20a9f4f |
| INT-001 | pass | graded | 41/41 | 16/16 | 130.6119737449917 | 11 | 10 | 20 | 8983 | 387559 | 329dea92599fa477c1bb687d11c81b4bb6e211bb4338f23b377ffb69c2b73362 |
| INT-001 | pass | graded | 39/39 | 16/16 | 172.2838150919997 | 16 | 15 | 22 | 7108 | 393552 | ce3fd290dab1e7c492f6c4968ca3fab78800a87c6824dbe531619a91a8feb62f |
| INT-001 | pass | graded | 40/40 | 16/16 | 176.33680745099264 | 14 | 13 | 20 | 7850 | 367271 | a32806dfb6ab187300a9cf01389dd09630fea71960f01a393533be85cad89926 |
| FEAT-001 | pass | graded | 150/150 | 18/18 | 189.55950926599326 | 23 | 22 | 20 | 13864 | 399381 | 31539a650db21e701e1bf18b41728ff6801d7f4cff1191a759bcfcb435ae64a2 |
| FEAT-001 | pass | graded | 140/140 | 18/18 | 213.12919484499434 | 29 | 28 | 26 | 16274 | 545338 | 2ab8fbd47345945ddb151ec647a46228923511fd1e613bff014e32fc26408899 |
| FEAT-001 | pass | graded | 140/140 | 18/18 | 176.75362998900528 | 21 | 20 | 18 | 12233 | 334453 | 22200debf95d277b2ea96242d6475ee2d66c322a4e959bf1b36b52223f26d3e9 |

## ornith-oct

**Ornith 1.5 35B-A3B (NVFP4)** · 2026-10 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | invalid_submission | edit_outside_editable_paths | — | — | 678.8883110500028 | 44 | 43 | 1445031 | 32022 | 0 | 3e2b357f6856a0bfdbb222f44d0165a582d1eecde8318ec78ecc455639d4ae68 |
| ALG-001 | pass | graded | 42/42 | 8/8 | 656.6570669189969 | 44 | 43 | 1725082 | 26711 | 0 | 8d0ed7fbbff56dd0f285766f9d50d434cddcf5fb25936158a7b2f9ff38ef921e |
| ALG-001 | pass | graded | 41/41 | 8/8 | 3409.0992969200015 | 100 | 99 | 7331556 | 95500 | 0 | 304549a6dbd3edd4ee0cc16af098b11310b57de7af5a87da900ece9d1919222b |
| ALG-002 | pass | graded | 130/130 | 11/11 | 2879.1057459349977 | 63 | 62 | 6025956 | 51638 | 0 | 36733014dbaf4fd9c9091aa60179069571913504f432bc07c3118431708037d0 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 1856.4674103979924 | 63 | 62 | 4125130 | 44044 | 0 | 91220e81944ab1a90c2f29c8972b451e5bd7f764c0296da786f0e7a22a12f6ca |
| ALG-002 | pass | graded | 130/130 | 11/11 | 2225.4310403560085 | 59 | 58 | 4051886 | 48469 | 0 | 4698cb65664decf553ba5d0264a963108f4beb3a96c14d366c2638de458811bd |
| INT-001 | task_fail | wall_budget_exceeded | — | — | 3608.688773439004 | — | 88 | — | — | — | eb2fe71e6da9b258c297900d126ae029260348904aefb7935e518e4b8dffb5fd |
| INT-001 | pass | graded | 39/39 | 16/16 | 2556.6716962240025 | 85 | 84 | 6240074 | 52587 | 0 | dca7d915819514d657ad92dfedfbc39f15f610e33b87ebfcf9f487895ee4ad92 |
| INT-001 | pass | graded | 40/40 | 16/16 | 1828.9653030700138 | 72 | 71 | 4666831 | 44399 | 0 | 33d9e214fe1fcbc3388a43cc16d61c03590bd427d6cb414864cc49000d09f231 |
| FEAT-001 | pass | graded | 142/142 | 18/18 | 3292.442178060999 | 74 | 72 | 6128912 | 70264 | 0 | 17e7b8fe2d875b9df660ce6cd166d299f6045ceb76d2e999fdac4cd92ec4fdf6 |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3601.987323501002 | — | 60 | — | — | — | ce07dbebebe145ee8fb240f6d67c26c73e7a328220d16413aab0504f70c6321e |
| FEAT-001 | pass | graded | 140/140 | 18/18 | 3532.832373289013 | 70 | 67 | 6771703 | 67255 | 0 | ced0d5b30a16f6614c4670105d891eca319295f3e8edca230a51a6429480eaa6 |

## ornith-128k-oct

**Ornith 1.5 35B-A3B (NVFP4, 128K)** · 2026-10 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 572.0096892179863 | 38 | 37 | 1403333 | 24788 | 0 | b0f60f90dd91ce8a07e4eb7dbabf36e62928cc46dfab2158bd331a8b58c8c065 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 978.3434771809843 | 69 | 68 | 2768218 | 35931 | 0 | 5319778b6d6e6cb120fe418e976663129399ea392ab9fc5ef5a0fd668195cb97 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 616.9731760239811 | 47 | 46 | 1478815 | 27278 | 0 | 3e9634e62c2d5ebb3ebb6b411bfa0efa0650353cd50879ed4dee0c0438f7100b |
| ALG-002 | pass | graded | 130/130 | 11/11 | 1210.0083032269904 | 59 | 57 | 2472932 | 33490 | 0 | a2ccdefbc8f4a130853a499a11a33d33ac38dac3fbab35f33a7e623ce9a30e35 |
| ALG-002 | invalid_submission | edit_outside_editable_paths | — | — | 1468.2354517130007 | 52 | 50 | 3381600 | 34937 | 0 | b1c5ac6320146aed6942a65ea9b4e21bd249a5bbdd163108c4722c38a48b38bd |
| ALG-002 | pass | graded | 130/130 | 11/11 | 1209.1011672879977 | 34 | 32 | 2385744 | 29026 | 0 | 09090974189087e5dd5ed26b4d13aad8b46e7780b8c9eb4bdc08c815926d4791 |
| INT-001 | pass | graded | 39/39 | 16/16 | 1411.7966387589986 | 69 | 68 | 3757232 | 40423 | 0 | c17cbfa1216e08b7aa1060c12bc02cc52df1cd6bace8fdf81e90b1d5c0c93918 |
| INT-001 | invalid_submission | edit_outside_editable_paths | — | — | 1661.2791540309845 | 73 | 71 | 4174552 | 38645 | 0 | 183c9604dc6f8d6896dd2e4ee89f0698cd220d07cf42a2428287c449f7eba56e |
| INT-001 | pass | graded | 39/39 | 16/16 | 1841.351417545986 | 81 | 79 | 3365349 | 62788 | 0 | 272185411bbad3f00034672d2751aba5e1fc318b9fd2c3112cac2a4b89ac34bc |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3609.1986323349993 | — | 90 | — | — | — | 24b877e3cc136ae4082b94433395bb1bad6bd0d8978df578dc964ddb182620a1 |
| FEAT-001 | invalid_submission | edit_outside_editable_paths | — | — | 3602.6757601549907 | — | 54 | — | — | — | 88b3ba41f01fb8ef669a643f13c21a7d743183b397b66d31248faae444239dfb |
| FEAT-001 | invalid_submission | edit_outside_editable_paths | — | — | 2693.8260685949936 | 64 | 60 | 3968776 | 77413 | 0 | 14cd1139f6dd1370fb55003eb53e78f9f6bee5b12012bed23cc8d7b4ca877029 |

## ornith-122b-oct

**Ornith 1.5 122B (EXL3)** · 2026-10 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 748.6152495279966 | 28 | 27 | 469743 | 14883 | 442368 | 952332142013a8b3852d1cfe5a828a77ae22a5726d8860bbd8a756bf4def24e2 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 652.8039856920077 | 38 | 37 | 533831 | 11877 | 622592 | eed413eeb8d889a6369a623a26ea586d81d3aa7643d893925c6a453398ec9971 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 639.9784071089816 | 35 | 34 | 506123 | 11787 | 540672 | 19845b7890c73911b669607909c1b10523321ed7b6013a9990077ce62d03a480 |
| ALG-002 | pass | graded | 131/131 | 11/11 | 1217.9246902489976 | 35 | 34 | 807256 | 20362 | 442368 | 9f6aac00d3c909bfa8a28856b1624a669538f3a7f0d9ffe1930c4a5f1ad7322e |
| ALG-002 | pass | graded | 131/131 | 11/11 | 999.8088143309869 | 18 | 17 | 720376 | 13739 | 294912 | 3a14c0dd3829257b0b6bdec19783d5cdb48f9e3d6bbf25ef8daaf01e2b598f50 |
| ALG-002 | pass | graded | 131/131 | 11/11 | 1082.9924563509994 | 25 | 24 | 541121 | 23410 | 409600 | 5cca4b3ab29912f39bb91b66b6bbeecd8272a1137e8eec1bde7dcf4fe41415e0 |
| INT-001 | pass | graded | 40/40 | 16/16 | 2847.236146412004 | 72 | 71 | 2761412 | 31602 | 1179648 | 4f637bcf3b613c7871e06b96824bf07e99a234a3593c374a70e586a719a63648 |
| INT-001 | pass | graded | 39/39 | 16/16 | 1792.0324319330102 | 52 | 51 | 1721467 | 19767 | 851968 | 25d7e7e3f700a0bb9f72b5a3805eca552679c80bd14bac8f83db02b16b28220a |
| INT-001 | pass | graded | 39/39 | 16/16 | 3129.282333743002 | 75 | 74 | 2761132 | 35283 | 1200128 | 8c53a37a0cbb73d2a0ae123bf0c8caed21e88b54f509ba7db86dd64e1533dc6b |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3601.8932122539845 | — | 43 | — | — | — | ec505ec0707c2dc61d6ad81d4614d3706b306413be1fc82b56c4e4d9b256f85a |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3601.893235602998 | — | 31 | — | — | — | 51be7844d44a45fb9408c3ba2a925bd951c8c09ff495fb9a4359121280c75533 |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3602.544160526013 | — | 45 | — | — | — | 79d762c92a6e4fc5bcb9fa34d69f87a010a79b558006a9cb142dd004db3853b5 |

## qwen38-oct

**Qwen3.8 Flash Next (FP4)** · 2026-10 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 42/42 | 8/8 | 950.5379345230031 | 38 | 37 | 750918 | 23366 | 610881 | 4d4eb9fe9826960b25721431e6b31e16c910ce5a0b829a88f40a4d17d57c1fdc |
| ALG-001 | pass | graded | 42/42 | 8/8 | 958.4764290750027 | 49 | 48 | 751713 | 24002 | 622045 | 21d37a313d8ebcc33cb58b70e24accaa1120a7cf3da1b5f35ca54681ca44ee8a |
| ALG-001 | pass | graded | 42/42 | 8/8 | 633.0906009690079 | 34 | 33 | 396156 | 19012 | 400350 | 7fc3f57a08e316a806128c6d0feb7ed53296ce74dc8be52f44edcec590511b44 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 1211.2351998770027 | 28 | 27 | 1184582 | 18847 | 305850 | c8e65ef7f21a2efdec84fe703ce4c8644bb37152bc973de9b1cde359249d80e3 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 1177.690864543998 | 27 | 26 | 1203414 | 18434 | 196737 | 2a6d05e535fb0cf1d3147b5dfca90fa1cdf88e102cac1732dcac4fd97d2294e9 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 1142.5973707340017 | 26 | 25 | 1115676 | 19014 | 178857 | 12b5fff6ff4c4911957b47abf1541dd14da5443502b811fb6e1e84a06a167f82 |
| INT-001 | pass | graded | 39/39 | 16/16 | 2227.582224362006 | 54 | 53 | 2104592 | 40301 | 811231 | 5b39ae01887970cbb36c45c6e0e030db0023a13d99903f36158f73a8020a78ab |
| INT-001 | pass | graded | 41/41 | 16/16 | 2350.4315264109755 | 60 | 59 | 2315442 | 40314 | 900995 | 414e4c2f61b3bfbca7ed617003765ca5b040abc978361cbe44c92e89ce7c950d |
| INT-001 | pass | graded | 40/40 | 16/16 | 3516.231801315007 | 83 | 82 | 4011083 | 44937 | 1362399 | c8b9743c0c4f6c8874b786b991bf38c54df67c6fb3e34d0886964b237c17bfec |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3610.021605637012 | — | — | — | — | — | e7aafcdf0616ff7ebe12b67db61d646377eb5dc18282879fc0bf6704e8e5c885 |
| FEAT-001 | pass | graded | 196/196 | 18/18 | 3390.782904737018 | 39 | 38 | 3235142 | 71606 | 381528 | df32b6ee9e1b31906a70cb9ec6dce00c4a90f141093c5d5bea1f2fb45f5d88af |
| FEAT-001 | pass | graded | 181/181 | 18/18 | 2066.362370549992 | 40 | 39 | 2045292 | 40960 | 505044 | 006fda3f23ee9b1d067b335a53b7a9b7abd7770f0cf46ab5569142a4c88b8a4f |

## ornith-dec

**Ornith 1.5 35B-A3B (NVFP4)** · 2026-12-16 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 1007.3485538039968 | 61 | 60 | 2280941 | 38425 | 0 | adff09f22a602c3474c848cdef448228d9064464c59bd3b59d15776577459ed6 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 2717.875362572013 | 53 | 52 | 5456020 | 49253 | 0 | 43b2902dc45f20e53c1badaa28d0a3a3a6630ca47eda481e8d22fedee3e4b592 |
| INT-001 | pass | graded | 39/39 | 16/16 | 1927.8991679330065 | 75 | 74 | 4292929 | 47073 | 0 | fc4325f4db132cc9669d78a779069b534d0cfcb88d3dec981baddca261b23d68 |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3602.593049201998 | — | 71 | — | — | — | 35f70bc3d204312a693f744c42308917a05e74c8db97884691c61b9bf3725260 |

## qwen38-dec

**Qwen3.8 Flash Next** · 2026-12-16 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 45/45 | 8/8 | 2969.499418831001 | 67 | 66 | 2675554 | 52177 | 1087542 | 8ed781a7d9ae0c681b66c5bc11e54cd0bc5f17a148c9125b20db9cd04be6ca42 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 2821.918276384 | 66 | 65 | 2585406 | 32059 | 996005 | 5c3035d5a0b80012e31b42d073d7eb20830d60a97fca01bd12a7e94d3e9c48b6 |
| INT-001 | pass | graded | 41/41 | 16/16 | 2368.9247507699984 | 59 | 58 | 1827843 | 39236 | 1015859 | b0039b86fea7174f953bfffc2932649fe035a9cd214dc3fe1dbb74ca715060b8 |
| FEAT-001 | invalid_submission | edit_outside_editable_paths | — | — | 2374.0131678399994 | 47 | 46 | 2225089 | 51362 | 837412 | db8ee2143cf3e902ff2709d48fbb482e36f7941771da0aae2e86e04f1201bedf |

## deepseek-1bit-32k

**DeepSeek V4.1 Flash 1214 (1-bit, 32K)** · 2026-12-16 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | graded | 36/41 | 4/8 | 1139.4287145380003 | 15 | 14 | 28280 | 6779 | 279436 | dece48230d04aeb34497f3994c3fe4f24c3e0f25c4279f227207e7d99e6f33db |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 705.8349258439994 | 10 | 6 | 29125 | 3432 | 166245 | 77f59ea16ba30e96210a9c85ae84e437df28bfe83779f255b014d4588365ac7d |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 293.32816333999654 | 10 | 9 | 8656 | 992 | 56805 | 35173286f4b6545eaa41171b7c56ecda7e93395256438962053aa60d2ed4e602 |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 175.59057939500053 | 5 | 4 | 9177 | 240 | 36434 | f63be8dd741db3345cfb3437a97851346577d8fb470d275a8ae37a6b96d41d61 |

## deepseek-2bit

**DeepSeek V4.1 Flash 1214 (2-bit)** · 2026-12-16 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | wall_budget_exceeded | — | — | 3602.5303504429976 | — | 10 | — | — | — | c8ca6c0a8f7d22a726df5ea99b7aad491262ef71e8d8e7b8c10b95c9fee32c6f |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 731.3516765120003 | 6 | 5 | 7155 | 539 | 35061 | b606de4096c7ae19126aef8f475487890d19c9cac212331ec83524d2910a8bde |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 921.4711973270023 | 4 | 3 | 7543 | 435 | 58412 | 7021cbf3d902fc53dfbcb960b6aefd69d17f7237181d49827414225a64bfa724 |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 913.858523312003 | 6 | 5 | 9270 | 292 | 36302 | 7adf54a98277552f0f813cdcd82cc337444534e964707b9569c3ef305e823a38 |

## deepseek-mia

**DeepSeek V4.1 Flash 1214 (Mia EXL3)** · 2026-12-16 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 294.67342376099987 | 26 | 25 | 36069 | 7472 | 523520 | 289542c2212e8ab8885ccd89b29f51ec1af41785b3c7f4cd9edafad08da80275 |
| ALG-002 | pass | graded | 133/133 | 11/11 | 496.931874119 | 24 | 23 | 78727 | 11233 | 838608 | 3738aeabcacfa32671bdabf24ea7e8f98acedc13ec6ed2d466e7cc582e7b8db5 |
| INT-001 | pass | graded | 40/40 | 16/16 | 705.7254976850018 | 38 | 37 | 71363 | 17387 | 1228688 | 17c13368d27e7f77736173a191655d811f57bad08a61bd6434b57ad16c652770 |
| FEAT-001 | pass | graded | 175/175 | 18/18 | 548.658246676001 | 29 | 28 | 106042 | 25151 | 1702048 | 38005ff05cfa75da0d3afae7e7286b435e896616771f1345d534c6d7bdd3b40c |

## deepseek-1bit-128k

**DeepSeek V4.1 Flash 1214 (1-bit, 128K)** · 2026-12-17 · Claude Code (Docker).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 2197.702396335997 | 24 | 23 | 34527 | 11734 | 648008 | e62bac0a3c1f99945fe0af3a57fa949199b4e3d177d102c74c5a62be3b96e699 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 2906.4577970139944 | 24 | 23 | 38078 | 12838 | 1081468 | d9c3c6157aa5bc0f7ee63035999e4c293865e908f7d35aa349cfffd376f146fd |
| INT-001 | task_fail | wall_budget_exceeded | — | — | 3611.423540967997 | — | — | — | — | — | d465ba2dc72db43c43989265b35043d766889f7c5512e372678ef10c89dcd220 |
| FEAT-001 | task_fail | wall_budget_exceeded | — | — | 3610.4110469689913 | — | — | — | — | — | 3970f17801ee8add401bc322e6ee69ed3dcb897c192682dc225724dfcad430cd |

## qwen4-smoke

**Qwen4 35B-A3B** · 2026-12-16 · Claude Code (Docker).

The client preflight failed. No benchmark case ran.

## gpt-6-luna-aab

**GPT-6 Luna** · 2026-12-16 · Codex CLI (host) v1.

ROS environment loaded by the agent.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | infra_error | graded | — | — | 99.26286539500143 | 1 | 9 | 364285 | 3106 | — | 90e7aa9d70ac8f46a122a08c57ee9c143f50d38f626cd0efacd9b3dd15a252fc |
| ALG-002 | pass | graded | 130/130 | 11/11 | 194.96007604600163 | 1 | 16 | 833598 | 5161 | — | a279878ca69c65d6387126fbf01bc1691f6ef26b8aacdb0eaacb7958c1261f8c |
| INT-001 | pass | graded | 39/39 | 16/16 | 321.06813183800114 | 1 | 23 | 1626773 | 6252 | — | 7caadd8c9ea5eda15ad7da9d9a3eeb91e1f9eae398e2f55870276d427d8c1c84 |
| FEAT-001 | pass | graded | 137/137 | 18/18 | 368.27512240199576 | 1 | 26 | 1470725 | 12773 | — | 8808a5fda511a0003b1219050bca5a02a067164c1f21b66507e075c7cd36c660 |

## gpt-6-luna-aab2

**GPT-6 Luna** · 2026-12-16 · Codex CLI (host) v2.

ROS environment loaded at startup.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 202.70661126900086 | 1 | 14 | 722166 | 4282 | — | 78f47505f1c03bf6aa18b2e5ddc38373cbf66d293c1399575418a908ec56767a |
| ALG-002 | pass | graded | 130/130 | 11/11 | 394.3572264530012 | 1 | 20 | 1511022 | 6732 | — | 291e42917d01829926e3e9661093de44e3d65a4d9d5b94d4248f67b6c25f69d4 |
| INT-001 | pass | graded | 39/39 | 16/16 | 486.170831165 | 1 | 28 | 1772913 | 9073 | — | f206d6d2b89dac9cf6b72d980016e448b6a82b238a0f858370b578500a3fa4ef |
| FEAT-001 | pass | graded | 139/139 | 18/18 | 508.6627757889946 | 1 | 26 | 2231567 | 11415 | — | 5b90eba898b81c3433c61bd598683517e4a7663618ab7e14a452b3fd5f064dab |

## gpt-62-sol-aab

**GPT-6.2 Sol** · 2026-12-16 · Codex CLI (host) v1.

ROS environment loaded by the agent.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 186.02081564800028 | 1 | 34 | 970105 | 5061 | — | c9c2a7535656db3ca2112856301b9287c143269502978563a8a2ab645ce8d155 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 226.78724267800135 | 1 | 31 | 1509420 | 4078 | — | 411f4bca173d53509a5444bce91f281a131b706ba39e5a68fccea13a9bcbfbe9 |
| INT-001 | pass | graded | 39/39 | 16/16 | 249.04089574400132 | 1 | 37 | 1158898 | 6367 | — | 427aead360d0f6e6715cc493d85a2cb1f4015ac49e3c943267f3b1d4fdf41fca |
| FEAT-001 | pass | graded | 152/152 | 18/18 | 382.2846256020057 | 1 | 48 | 2040270 | 11255 | — | b2e713e81ed53d96362c73bb9ac8cbb760c1732f29ff73282feb52b54c908337 |

## gpt-62-sol-aab2

**GPT-6.2 Sol** · 2026-12-16 · Codex CLI (host) v2.

ROS environment loaded at startup.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 42/42 | 8/8 | 236.7535404759983 | 1 | 20 | 724314 | 4020 | — | 01e12af244d3f4d9c833c03a4ee86258d944e02c2b5b46709d2ed0363661959e |
| ALG-002 | pass | graded | 130/130 | 11/11 | 272.52002716899733 | 1 | 29 | 1442669 | 4393 | — | ee0cb5e7c3a569ae1e77f33811aa3a3b784b09ad8d93f4c422329cabb8e98f3b |
| INT-001 | pass | graded | 40/40 | 16/16 | 351.25135561000207 | 1 | 37 | 1758628 | 6743 | — | a8b04f2da51ae5e0ce7504808ee8fde5b580bde1ae8cf7dadcc23dcfd9d18374 |
| FEAT-001 | pass | graded | 146/146 | 18/18 | 365.14903636200324 | 1 | 53 | 1854740 | 11330 | — | 0785f95deb235b00402f17aae74c88a9e631943442ed09724a63a3e1a66f650c |

## ornith-file

**Ornith 1.5 35B-A3B (NVFP4)** · 2026-12-16 · File-only adapter.

The run ended at the adapter turn limit with an empty patch.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | graded | 36/40 | 4/8 | 134.9825564950006 | — | 9 | 56078 | 9752 | — | e6c5ee1803549dbd01746b58d9e34b3f8d71c685e20214e71005f44023a63f74 |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 140.7703349330004 | — | 10 | 65697 | 6795 | — | 0f5b2edf47a3d2f73be54b4aad98012edde5ca55d3bccb358334bc1f0c9b21c8 |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 181.20987798900023 | — | 12 | 74339 | 8196 | — | 3b28bc80b078b3693da3a0b0dd942a21a22b741c3b3602b0c3aebede85ab5a58 |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 76.4866618269989 | — | 2 | 52185 | 793 | — | 81a107d499791dfa859eb65cfa84158c4138371f4bf05242a4ff617f7732ee2e |

## deepseek-file

**DeepSeek V4.1 Flash 1214 (1-bit)** · 2026-12-16 · File-only adapter.

The run ended at the adapter turn limit with an empty patch.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | graded | 36/40 | 4/8 | 1613.045409895003 | — | 11 | 83800 | 11950 | — | 329edbbbaf91c100f7ae3d8cd6122d429b0dd8da60cd296363f015866d0a9b8d |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 584.3826024180016 | — | 18 | 81013 | 2457 | — | 714a322ec7604123c20e3b89dcfeb6f3e08580fba2cd815db8bb66a63b664273 |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 321.6313862069983 | — | 1 | 33957 | 1368 | — | 06bf28ee2fdfbf47501116b8798a4f8d668ebf1cfdd5b99e6b45faf7af2479db |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 707.4045277600017 | — | 27 | 127204 | 3003 | — | a1a57c77c7d9e0de68434187466e15d8720318911ef787445dbe4bac87c8a546 |

## qwen4-file

**Qwen4 35B-A3B** · 2026-12-16 · File-only adapter.

The run ended at the adapter turn limit with an empty patch.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | graded | 36/40 | 4/8 | 415.52326817299763 | — | 12 | 65982 | 13980 | — | 57765d49d3a9fe1dbd202fd8bd4df5e06925e1a31e1649993f70b287f224a554 |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 150.91951855499792 | — | 14 | 74084 | 2931 | — | 5814aa1a3f6baaebebd14462d51447b23d61ac9142a60aca9a058d6b63498c76 |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 257.6449245279946 | — | 14 | 72873 | 5208 | — | c32ea3162413df26946eabd8ef9768257448ab109b284ec9db9ecf51d89a32ad |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 105.08313915500185 | — | 11 | 79645 | 687 | — | f550a10f0e1ff025bd02380236091c56ae969e1cd53aa03bca9244c92fedc811 |

## qwen38-file

**Qwen3.8 Flash Next** · 2026-12-16 · File-only adapter.

The run ended at the adapter turn limit with an empty patch.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | graded | 36/40 | 4/8 | 314.57800956199935 | — | 10 | 60970 | 13767 | — | e6ef4d9076b77f19d83bea1e90445778c18ff330276fcba8e32e9a17c3346365 |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 167.9140150480016 | — | 13 | 63079 | 4811 | — | 7e674ef377f3bd079c132d96bafc9f2bf6a26a5a101f44bed89e1bd2344fdc8c |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 125.0719435630017 | — | 19 | 95836 | 1333 | — | fbd13425497a1f1916f4d5044a42941aeb006df24dfc4f0d44a05a29e672c5c8 |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 89.01357084899792 | — | 1 | 38568 | 757 | — | 2e75315da4aa425b008e2c88047347fca970ab639bdd5072c684430255d5cb72 |

## deepseek-2bit-file

**DeepSeek V4.1 Flash 1214 (2-bit)** · 2026-12-16 · File-only adapter.

The evaluation record marks the Autonomy run as unexecuted.

## ornith-pilot

**Ornith 1.5 35B-A3B (NVFP4)** · 2026-10-20 · Docker pilot.

The earlier submission was invalid. The 41/41 reference grading is recorded separately in the [sandbox documentation](sandbox.md#プロンプト).

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | invalid_submission | edit_outside_editable_paths | — | — | 1335.515975538001 | 45 | 44 | 2044719 | 39381 | 0 | 33a0a7a5985cc44a2bf00c825ce1b9e022ec422fa4c3d8a3cc69c41e36b45767 |
| ALG-001 | pass | graded | 42/42 | — | 862.5768596209964 | 40 | 39 | 1639568 | 31287 | 0 | 6085a712f8b487bfeff7a4836877e31dbf6061f62fae469ee020f8bec1f18cb0 |

## qwen38-discarded

**Qwen3.8 Flash Next (FP4)** · 2026-10 · Discarded setup attempts.

Setup incidents were excluded from the October run totals.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | task_fail | graded | 36/40 | 4/8 | 32.48943108999811 | 1 | 0 | 0 | 0 | 0 | f3a632653e352febf7971f13c04c10d97396b19b1b1a31d98e23ca4385132874 |
| ALG-001 | task_fail | graded | 36/40 | 4/8 | 33.14203239600465 | 1 | 0 | 0 | 0 | 0 | 1434ef2d9257d4d6445553632ab699ede8de1b85e0685ce248399ee3daa37473 |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 54.43949439399876 | 1 | 0 | 0 | 0 | 0 | 0b285db962da02184c254c4bfb0058f179bd22936c23b1a3898cb58a377356df |
| ALG-002 | task_fail | graded | 122/129 | 4/11 | 50.33304049100843 | 1 | 0 | 0 | 0 | 0 | c40cb9a014282e49a41296f8e0718efd9300493c1e152c41c4ee89cd775a9574 |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 71.25600517900602 | 1 | 0 | 0 | 0 | 0 | 88aa92f691f6ffa3cf417f2eab7a7637b8828d96f9e881d58e9759186b13b60b |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 61.405186340998625 | 1 | 0 | 0 | 0 | 0 | d85fe447c9011ab2e1b52497b568897bb69c7ce1630e342fd836fb22df336b5c |
| FEAT-001 | task_fail | graded | 121/136 | 3/18 | 55.552747505993466 | 1 | 0 | 0 | 0 | 0 | 8f830aef1160c132d3bd0cbf1b6bd4290d71e0d97adaa8c17f3aca5bd8edd3ba |
| INT-001 | task_fail | graded | 32/38 | 10/16 | 71.64898114699463 | — | 0 | — | — | — | 5311781c18e0275acc531c784c0ebc6b30d51d4d0ae6cf42ddb6378f7c0b718a |
