# Benchmark run records / 実行記録

[English README](../README.md) · [日本語版 README](README.ja.md)

全実行記録のアーカイブです。採点未完了、未計測・欠損、事前確認停止、比較条件が揃わない記録もここに保管します。

記録の日付は、元の実行マニフェストの開始時刻（`start_utc`）に合わせて UTC で表記しています。JST は UTC より9時間進んでいるため、UTC で15時以降に始まった実行は JST では翌日になります。

テストの分数は合格件数／総件数です。採点専用テストは、必須スイートの件数が事前定義と一致した場合に掲載しています。キャッシュ読取はクライアントの最終結果を参照し、SHA-256 は元の実行マニフェストを指します。記録形式は [runner の実行記録](runner.md#実行記録)を参照してください。

2026年10月の Claude Haiku 5.5 と Claude Sonnet 5.5 は、実行時に使用した専用ランチャーの保存版を確認できていません。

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

## sonnet-isolated-dec

**Claude Sonnet 5.5** · 2026-12-17 · Claude Code 2.1.293 (isolated sandbox). Requested model and recorded response model: `claude-sonnet-5-5`.

Isolated launcher, saved copy SHA-256 `e4be2590b3c2ba2452ce91af1f8542d8166c70014faacda09c2480d7685ce27c`, runner commit `d345165`. Hosted Anthropic API with OAuth client authentication. Three attempts per case, run sequentially and alternating with [Claude Haiku 5.5](#haiku-isolated-dec). Agent container limits: 4 CPUs, 8 GiB memory. Budgets: 3,600 s wall clock, 128,000 output tokens, 200 tool calls (unit: model-emitted call), 200 upstream requests. Seconds are the total run duration recorded in `run.json`. All 12 attempts passed grading.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 89.0684625589929 | 9 | 8 | 14 | 3728 | 78935 | 24b4b3cd7ca9ce610f609837fd6481bed4c3187de15ba932a2e5aa394d3a3c8f |
| ALG-001 | pass | graded | 41/41 | 8/8 | 75.73573596999631 | 9 | 8 | 14 | 3454 | 82500 | 294a64bd9e57ce5c33da33e8840856fdee592f4f8772117a29ae7623d35dfbec |
| ALG-001 | pass | graded | 41/41 | 8/8 | 91.4055608229828 | 10 | 9 | 18 | 3597 | 111313 | 466557aa0cf2bd8b64c642d4ba123235b8c38b8f3bea0124564835a789e7dade |
| ALG-002 | pass | graded | 130/130 | 11/11 | 250.00339942399296 | 14 | 13 | 26 | 5181 | 227958 | 54dacead09a4a12fe362ca8fa4c218aa3adb2bef2d920ede6ada7ce2e7fd1122 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 145.2560488570016 | 9 | 8 | 14 | 3466 | 95829 | 533a6d4187d99796a22eaceac52d37bf9b5419450fa96f8f5ad8c02c1239ad61 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 152.23340933801956 | 12 | 11 | 20 | 4948 | 168552 | 63a763ba63c93cb2a5f100ba79a6c59e1d3d02cfffa745fc0656c866d8dd428c |
| INT-001 | pass | graded | 39/39 | 16/16 | 179.54499506298453 | 9 | 8 | 16 | 4419 | 141869 | 797e5ab0a471fddb056ac056cedc97ab523d210faa9fee1711cd29696484d371 |
| INT-001 | pass | graded | 39/39 | 16/16 | 171.3889547949948 | 8 | 7 | 16 | 5073 | 127757 | 1650b128a5aec9619af284dd14cfd968f4858ff95d0d60061d60d441c1df3ca9 |
| INT-001 | pass | graded | 39/39 | 16/16 | 169.70303464497556 | 10 | 9 | 16 | 4872 | 158955 | 7342593211400631dcc96a7754ceda80bb2ba5683ce39697f094623233756bec |
| FEAT-001 | pass | graded | 140/140 | 18/18 | 201.53729502300848 | 11 | 10 | 22 | 9591 | 199150 | 188dcf631b5fe9bbb66ab1bb766aba8c45aaeb872cf6d9ef6cb77bf83a5be890 |
| FEAT-001 | pass | graded | 152/152 | 18/18 | 216.81811231697793 | 15 | 14 | 26 | 14962 | 290523 | 387a7f72b471cf19e56d2923ee504caa25d809630c57ffce40575387088ecf21 |
| FEAT-001 | pass | graded | 148/148 | 18/18 | 156.92130807699868 | 7 | 6 | 14 | 8848 | 107054 | 1c6127920387e8c013de46bd84440c629b1da1af7008a09575f19fc47bd5a95e |

## haiku-isolated-dec

**Claude Haiku 5.5** · 2026-12-17 · Claude Code 2.1.293 (isolated sandbox). Requested model and recorded response model: `claude-haiku-5-5`.

Same launcher, runner commit, container limits, budgets, and attempt schedule as [Claude Sonnet 5.5](#sonnet-isolated-dec). For each case, the candidate image ID, egress image ID, bundle SHA-256, grader test SHA-256, catalog SHA-256, and prompt SHA-256 are identical between the two configurations. All 12 attempts passed grading.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 83.04891643600422 | 8 | 7 | 14 | 6666 | 98512 | fccd1c291f81f48e4391c4da06ffe3f1c5259d85f73108a68042362988b7f0c2 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 106.39806678899913 | 16 | 15 | 28 | 8142 | 252213 | ae7f5dfb1cf6b248971f5c95e358d599995d9ae98e592a652df5ce22590deb63 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 112.81410814300762 | 14 | 13 | 24 | 9362 | 212327 | b1762647f989afbb987ec7c55041f38e46acae9fb650410b2d8f356e46c1fa6e |
| ALG-002 | pass | graded | 131/131 | 11/11 | 240.39023561700014 | 22 | 21 | 38 | 14750 | 724131 | 62681ce00605f18d2a9aeb9cb5cf761e0a1f09bc8a58660ecf19a3a43dda278d |
| ALG-002 | pass | graded | 130/130 | 11/11 | 282.9124975960003 | 33 | 32 | 58 | 22616 | 1365402 | 4a35935410bc5bc78f53699bc261635298e30858893d21bde89ece8ee7427f5b |
| ALG-002 | pass | graded | 130/130 | 11/11 | 212.04041123698698 | 19 | 18 | 34 | 13324 | 460185 | 6da2f2a9f08f5aca5d454b6e8fc7ab4286170819beb5ac5c1204bf5ac4b115f5 |
| INT-001 | pass | graded | 40/40 | 16/16 | 230.68400521299918 | 19 | 18 | 38 | 23410 | 666836 | a3f6a13666c3eee948d5cc9052be83e949f51fff2426e4d2fa03c86a4cd6d95b |
| INT-001 | pass | graded | 40/40 | 16/16 | 243.2223898989905 | 21 | 20 | 40 | 14867 | 692725 | 387bc6e5d21dd753f1e134f3e736f8ea3132e999823b2edc04595e359d3ca40f |
| INT-001 | pass | graded | 40/40 | 16/16 | 283.0213569419866 | 25 | 24 | 50 | 21941 | 1021075 | 99041d3ae1f215b93373fe099fed888d8a54e05b56816aef30cb61cc4616f365 |
| FEAT-001 | pass | graded | 184/184 | 18/18 | 497.39782268798444 | 45 | 44 | 72 | 56958 | 2124425 | a9d92ab1eb7b006f40bb1a56d99cf07191e772b0a4caaedfc8097326fc7c6da8 |
| FEAT-001 | pass | graded | 150/150 | 18/18 | 301.6836280080024 | 22 | 21 | 34 | 39255 | 763111 | f908b4822d485484fcccd9ae6ba62d4e096e2ea24dc44e3e0941960a06a5637a |
| FEAT-001 | pass | graded | 152/152 | 18/18 | 306.12914626998827 | 32 | 31 | 40 | 41902 | 1170271 | 91fea1cce85dcfc70039de626187aa0cf0a551b249799d268a524690eadd9654 |

| Case | Candidate image ID | Egress and grading image ID |
| --- | --- | --- |
| ALG-001 | `sha256:df233b931452ffd50e3d5414efdb6ab6df87ee1828aa06e0ac3a03ec1cea6273` | `sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407` |
| ALG-002 | `sha256:e35f33cf819d71f3665a4c8c58190ca22118849315509b4688f9d6bab80b5695` | `sha256:14124afddfa1c97d43c3e68fffa23a9c2531835984e2de68f043b56357aa1b1e` |
| INT-001 | `sha256:c42f8182c574930056ef7de362877f244989b31ef925c6c403a9259229596790` | `sha256:75428231f43e9d357052425439dbb041cc29cff2b5a22e5f8d964cddb7a89a70` |
| FEAT-001 | `sha256:3618aa1325f1bfd13832d5045f382689f8a0d2d4617e4a570341a3ed5301954b` | `sha256:40e23241672db02c05691a6da35cda6d793c11788990243f952197a3028e9472` |

## office-deepseek-opencode-dec

**DeepSeek-V4.1-Flash-1214 (office, serving stack v1.4.5)** · 2026-12-18 · OpenCode 2.5.1 (isolated sandbox). Requested model and recorded response model: `DeepSeek-V4.1-Flash-1214`.

Sequential execution, three attempts per case. Agent container limits: 4 CPUs, 8 GiB memory. Budgets: 3,600 s wall clock, 128,000 output tokens, 200 tool calls (unit: model-emitted call), 200 upstream requests. All 12 attempts passed grading.

This configuration is kept here and is not in the README comparison table. Its candidate image IDs differ from the Claude Code isolated runs for every case, and it used the ALG-001 grading image (`sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407`) as the egress image for all four cases. The saved run copies do not include the OpenCode agent Dockerfile, so the saved build of that image cannot be identified from the run records, which [the OpenCode documentation](opencode.md#比較手順と検証範囲) requires for comparison-table listing. No second OpenCode configuration with matching conditions is recorded.

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 263.77052673100843 | 17 | 22 | 239320 | 8963 | 220256 | 0927eca9f34bf5f995de483bc7d96989bf7721f9869011a7baf944afae3c591b |
| ALG-001 | pass | graded | 42/42 | 8/8 | 175.0582267039863 | 8 | 13 | 73728 | 5243 | 63152 | d126c3ba143418847ead999a14da2c964dd3455c2e489918fe2606dc7de1a7e5 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 213.96705254598055 | 12 | 17 | 164646 | 7428 | 146960 | 8c820a8e27c2f4a60c4039ad274ab876927867382bffd5c0e0d1280d3664b8c1 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 461.21011312201153 | 14 | 17 | 630603 | 12615 | 568144 | e1a16d43405871497bb5f6a1b55ff812a367e7841f3700db295a2206012e0e8c |
| ALG-002 | pass | graded | 132/132 | 11/11 | 404.4907915920194 | 16 | 21 | 803158 | 10801 | 742208 | ad5aa26394aeeeae18b64e87f21036c637e5bd4ce58034e698052d4e0ec6dc0d |
| ALG-002 | pass | graded | 132/132 | 11/11 | 543.1864618120017 | 14 | 25 | 534750 | 12854 | 480544 | 21883083d20220f1a43967705de959d0d9836d85ccf27a2a39f8918d49ad6d04 |
| INT-001 | pass | graded | 41/41 | 16/16 | 516.2451528529928 | 19 | 30 | 753139 | 13913 | 697472 | f12acf6ec42b8420be6c52e535a1237a7f4620446d077d9fa745a69c2d7f5002 |
| INT-001 | pass | graded | 39/39 | 16/16 | 392.50453340099193 | 15 | 23 | 654673 | 10102 | 599792 | 6790c65bc0572a8dd717f42d1e9e14b156d214f58f83e4e3edefb357bf586083 |
| INT-001 | pass | graded | 41/41 | 16/16 | 574.7086711190059 | 16 | 38 | 549864 | 13040 | 503360 | a0d38014caa68d54f243fc19b37767c9a62d3cc0a0549f29df404afbe58aa2a3 |
| FEAT-001 | pass | graded | 139/139 | 18/18 | 692.7740685120225 | 15 | 18 | 854760 | 31578 | 777168 | 41677b823628a50f6f21294b547b6e07b16ccc099d4b0e5bb6ad4df069204f36 |
| FEAT-001 | pass | graded | 178/178 | 18/18 | 689.2434525539866 | 24 | 41 | 1661945 | 36732 | 1558768 | 4235f33980c39f57c6fc1b3686d94d3f7f719845b3f66290008d5db705dbda0c |
| FEAT-001 | pass | graded | 184/184 | 18/18 | 657.9343223060132 | 24 | 38 | 2288017 | 37745 | 2156240 | 04f37b900d62bb50499070aa035206f73ae1e4ec8bd33be8ac500b363ba88ed9 |

| Case | Candidate image ID | Egress image ID | Grading image ID |
| --- | --- | --- | --- |
| ALG-001 | `sha256:cecdc3fcc527f5b0a45712f49fbb23d56fac49f000ec8af621228364e48dfa64` | `sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407` | `sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407` |
| ALG-002 | `sha256:fe15ada7d466e5a4aa9708a406201c56f370eba344029f1e15b6728deb3b18ec` | `sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407` | `sha256:14124afddfa1c97d43c3e68fffa23a9c2531835984e2de68f043b56357aa1b1e` |
| INT-001 | `sha256:13f81fdb46ffea78a3d98292b4f4f07196461dcfc4fda0e4e93e91582f312746` | `sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407` | `sha256:75428231f43e9d357052425439dbb041cc29cff2b5a22e5f8d964cddb7a89a70` |
| FEAT-001 | `sha256:682cec55e94d5d6da84af6e7e55f16b35577bd364f910256af4bcc6be81068af` | `sha256:09653c30a388dbf9974d783c5e85d1ccc3df8d3cd52ce02f91c49abb2cc12407` | `sha256:40e23241672db02c05691a6da35cda6d793c11788990243f952197a3028e9472` |

## v2-python-preview-dec

**Draft v2 Python preview** · 2026-12-18 · six draft cases (FEAT-002, INT-002, INT-003, ALG-003, FEAT-003, ALG-004), one attempt per case per attempt series.

This preview uses a different case set from v1 and grades submissions with a local private verifier instead of the v1 container grading. It is kept here only.

Claude Sonnet 5.5 (Claude Code) was started three times: the initial series and retry1 and retry2. The initial series stopped at agent start in all six cases. In retry2, the runner graded and passed FEAT-002 and INT-003; ALG-003 ended as `invalid_submission` (`edit_outside_editable_paths`, added `starter/__pycache__` bytecode files); INT-002 ended as `infra_error` (`sandbox_cleanup_failed`); FEAT-003 and ALG-004 ended as `infra_error` (`agent_start_failed`). A separate preview summary marks the retry2 ALG-003 submission as passed after its own grading, but the runner record does not grade it.

Office DeepSeek-V4.1-Flash-1214 (OpenCode 2.5.1, serving stack v1.4.5) ran in retry2, after the Sonnet retry2 series, and passed all six cases.

| Attempt | Model configuration | Client | Case | Status | Reason | Tests passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Start (UTC) | Run manifest SHA-256 |
| --- | --- | --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| initial | claude-sonnet-5-5 | claude-code (version not recorded) | FEAT-002 | infra_error | agent_start_failed | — | 53.92755046900129 | — | — | — | — | — | 2026-12-18T07:33:37Z | 60496b28c314766637d1cc43f784d7399aa1d0b3a1066f4612d5d7133e6d0f96 |
| initial | claude-sonnet-5-5 | claude-code (version not recorded) | INT-002 | infra_error | agent_start_failed | — | 32.93179676900036 | — | — | — | — | — | 2026-12-18T07:34:32Z | 57b0b0ac94d1e603517df0362bbcceb34278d1cb92a059fb19df1a35af2eb51a |
| initial | claude-sonnet-5-5 | claude-code (version not recorded) | INT-003 | infra_error | agent_start_failed | — | 30.5273598190106 | — | — | — | — | — | 2026-12-18T07:35:06Z | b8aa15f641c6d1f23200c96110596389c5e41ebd1d1437130a2bad67b65e9b91 |
| initial | claude-sonnet-5-5 | claude-code (version not recorded) | ALG-003 | infra_error | agent_start_failed | — | 30.88317872202606 | — | — | — | — | — | 2026-12-18T07:35:38Z | 631343caa295c05cc0ba8121038bbbf927f285160ca5cf55a437d08a5f5f3c19 |
| initial | claude-sonnet-5-5 | claude-code (version not recorded) | FEAT-003 | infra_error | agent_start_failed | — | 30.524077549023787 | — | — | — | — | — | 2026-12-18T07:36:11Z | dec123e6297fb30511b5f9c6236d6bdfc3ac6c35c6f7b8d0dca35ec765628d6f |
| initial | claude-sonnet-5-5 | claude-code (version not recorded) | ALG-004 | infra_error | agent_start_failed | — | 31.05553392699221 | — | — | — | — | — | 2026-12-18T07:36:42Z | 2931c82ad736711f6234d3d3a1fec4ec59bba3fd3db5338426ed1f77338e08de |
| retry1 | claude-sonnet-5-5 | Claude Code 2.1.293 | FEAT-002 | infra_error | agent_start_failed | — | 59.67264959300519 | — | — | — | — | — | 2026-12-18T07:41:50Z | 3e51223937709b57b19ac6973cbeb89b93f789756b11e6e3fa499bea2a58877d |
| retry1 | claude-sonnet-5-5 | Claude Code 2.1.293 | INT-002 | invalid_submission | edit_outside_editable_paths | — | 87.68600016197888 | 3 | 2 | 6 | 1345 | 18646 | 2026-12-18T07:42:50Z | 551c76908f0213655ff24651944c0aa2f835164f22cbf3500c0eb0bba3c23e89 |
| retry1 | claude-sonnet-5-5 | Claude Code 2.1.293 | INT-003 | pass | graded | 92/92 | 97.20719903497957 | 3 | 2 | 6 | 971 | 24253 | 2026-12-18T07:44:19Z | e909777be61810f74c9be5ab65986beaaa71c1e031f13eaeed7e9ce91757f18c |
| retry1 | claude-sonnet-5-5 | Claude Code 2.1.293 | ALG-003 | infra_error | sandbox_cleanup_failed | — | 71.90606313000899 | — | — | — | — | — | 2026-12-18T07:45:57Z | 91a6a6dd0924b276519b3317c2bdbeece7872d5e0d99ff87798c67902b4c7b83 |
| retry1 | claude-sonnet-5-5 | Claude Code 2.1.293 | FEAT-003 | infra_error | sandbox_cleanup_failed | — | 213.73379946500063 | 4 | — | — | — | — | 2026-12-18T07:47:09Z | 86c0e4beeea788961f7cd40f2301dfb5775b2eeed37de67a2d76695e26e8dce3 |
| retry1 | claude-sonnet-5-5 | claude-code (version not recorded) | ALG-004 | infra_error | agent_start_failed | — | 31.77921774299466 | — | — | — | — | — | 2026-12-18T07:50:47Z | 0de2f0cc92a97333cbb199b9552e8bd33e5deef9ef70888d489e3298da2ac7d5 |
| retry2 | claude-sonnet-5-5 | Claude Code 2.1.293 | FEAT-002 | pass | graded | 80/80 | 91.7529596730019 | 3 | 2 | 6 | 3097 | 24681 | 2026-12-18T07:52:13Z | ece1c477882a5576f42cb244a14fd0bdecee3ae60210e661ce202b141fd2cc6b |
| retry2 | claude-sonnet-5-5 | Claude Code 2.1.293 | INT-002 | infra_error | sandbox_cleanup_failed | — | 160.63505488898954 | — | — | — | — | — | 2026-12-18T07:53:45Z | e00dbeef5dba63f354b9c7fc842ce768f2114106c1f0c9734caecfa10ac15eee |
| retry2 | claude-sonnet-5-5 | Claude Code 2.1.293 | INT-003 | pass | graded | 92/92 | 103.2186771070119 | 3 | 2 | 6 | 853 | 28138 | 2026-12-18T07:56:41Z | 25c365c4b3867c63efa556456c035e658abc1108e0887184da53bf1f6f41b5d6 |
| retry2 | claude-sonnet-5-5 | Claude Code 2.1.293 | ALG-003 | invalid_submission | edit_outside_editable_paths | — | 105.66441032101284 | 3 | 2 | 6 | 2181 | 23532 | 2026-12-18T07:58:26Z | 6a2a62a8ceda23cae32ee902adddda1755014e18119729e51fcfb8adfc3f9d1e |
| retry2 | claude-sonnet-5-5 | claude-code (version not recorded) | FEAT-003 | infra_error | agent_start_failed | — | 30.97458362398902 | — | — | — | — | — | 2026-12-18T08:00:14Z | 64c3874cd3a6afb622e3eec393302e5b64248a5a67fb3bdaef7d9183b8882532 |
| retry2 | claude-sonnet-5-5 | claude-code (version not recorded) | ALG-004 | infra_error | agent_start_failed | — | 32.57783482098603 | — | — | — | — | — | 2026-12-18T08:00:51Z | e4af5f2f252000c1770631765bcaab878468bbbec323869a33c29cc102b54911 |
| retry2 | opencode-deepseek-v4.1-flash-1214 | OpenCode 2.5.1 | FEAT-002 | pass | graded | 80/80 | 295.41503678500885 | 6 | 5 | 76207 | 14711 | 54496 | 2026-12-18T08:01:31Z | 0213f2c04756330cd42bb55f6fa8d993c8f579a6357b2014e9a376e3c1340ef8 |
| retry2 | opencode-deepseek-v4.1-flash-1214 | OpenCode 2.5.1 | INT-002 | pass | graded | 91/91 | 155.4072853589896 | 7 | 11 | 59717 | 6617 | 48192 | 2026-12-18T08:06:27Z | 4cf59c875ec05da98298434233b3e2d7db91750d7a0c78003a92add41690ff17 |
| retry2 | opencode-deepseek-v4.1-flash-1214 | OpenCode 2.5.1 | INT-003 | pass | graded | 92/92 | 134.32436531499843 | 5 | 4 | 38862 | 5351 | 28384 | 2026-12-18T08:09:03Z | bd2c4f41284f2749a8d3d85afdf107063018a8e28db3737d0f7e60fc7e53ec2a |
| retry2 | opencode-deepseek-v4.1-flash-1214 | OpenCode 2.5.1 | ALG-003 | pass | graded | 100/100 | 264.4709570860141 | 9 | 9 | 125144 | 13785 | 104528 | 2026-12-18T08:11:18Z | fbf85925f3103eb987d8281ffd8721a77484f8781418cd27501a25ab524ede41 |
| retry2 | opencode-deepseek-v4.1-flash-1214 | OpenCode 2.5.1 | FEAT-003 | pass | graded | 135/135 | 449.6510351939942 | 10 | 11 | 226994 | 25946 | 194560 | 2026-12-18T08:15:43Z | 6b60f8f6b6f69c2864b7278e74a0475e9390ae923499f987ed54d00049b95f26 |
| retry2 | opencode-deepseek-v4.1-flash-1214 | OpenCode 2.5.1 | ALG-004 | pass | graded | 165/165 | 602.5454724179872 | 21 | 25 | 695386 | 36447 | 651600 | 2026-12-18T08:23:13Z | 78e16798e764fde3da4121b406400ba02e7f23ea21acc2c066be110228acaebd |
