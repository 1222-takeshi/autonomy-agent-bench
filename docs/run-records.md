# Benchmark run records / 実行記録

[English README](../README.md) · [日本語版 README](README.ja.md)

全実行記録のアーカイブです。採点未完了、未計測・欠損、事前確認停止、比較条件が揃わない記録もここに保管します。

記録の日付は、元の実行マニフェストの開始時刻（`start_utc`）に合わせて UTC で表記しています。JST は UTC より9時間進んでいるため、UTC で15時以降に始まった実行は JST では翌日になります。

テストの分数は合格件数／総件数です。採点専用テストは、必須スイートの件数が事前定義と一致した場合に掲載しています。キャッシュ読取はクライアントの最終結果または記録された egress 集計を参照し、SHA-256 は元の実行マニフェストを指します。記録形式は [runner の実行記録](runner.md#実行記録)を参照してください。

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

## office-deepseek-opencode-dec

**DeepSeek-V4.1-Flash-1214（DGX Spark 2 台、serving stack v1.4.5）** · 2026-12-18 · OpenCode 2.5.1（隔離 sandbox）。

逐次実行、4 ケース各 3 試行（計 12 試行）。クライアントは OpenCode 2.5.1（隔離 sandbox）。要求モデルと全試行の実応答モデルは `DeepSeek-V4.1-Flash-1214`。agent コンテナの上限は 4 CPU・8 GiB。予算は壁時計 3,600 秒、出力 128,000 トークン、ツール呼び出し 200 回（計数単位: model-emitted call）、上流リクエスト 200 回。採点の上限は 1,800 秒。全 12 試行が採点に合格した。最初の試行の開始から最後の試行の終了までは 5,597 秒。

この構成は [1 台の逐次実行](#home-deepseek-opencode-p1-dec) と、記録されたクライアント版、実応答モデル、ケースごとの候補・egress・採点イメージ ID、bundle・採点テスト・プロンプトのハッシュ、保存された launcher・adapter・egress のハッシュ、資源上限、予算、試行数が一致する。ただし保存コピーには OpenCode 用 agent Dockerfile（Claude Code 用と Codex 用のみ保存）が含まれず、別に保管したビルド時の保存版を元マニフェストから特定できないため、[OpenCode の比較手順](opencode.md#比較手順と検証範囲)に従い README 比較表には証跡の欠損を注記して掲載する。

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

## home-deepseek-opencode-p1-dec

**DeepSeek-V4.1-Flash-1214（DGX Spark 1 台、EXL3 1.55bpw、コンテキスト長 1,048,576、4 スロット）** · 2026-12-19 · OpenCode 2.5.1（隔離 sandbox）。

逐次実行、4 ケース各 3 試行（計 12 試行）。クライアントは OpenCode 2.5.1（隔離 sandbox）。要求モデルと全試行の実応答モデルは `DeepSeek-V4.1-Flash-1214`。agent コンテナの上限は 4 CPU・8 GiB。予算は壁時計 3,600 秒、出力 128,000 トークン、ツール呼び出し 200 回（計数単位: model-emitted call）、上流リクエスト 200 回。採点の上限は 1,800 秒。全 12 試行が採点に合格し、違反と予算超過はなかった。段階全体の所要時間は 6,925.85 秒（115.4 分）。

[2 台の逐次実行](#office-deepseek-opencode-dec) と上記の記録項目が一致するが、保存コピーには OpenCode 用 agent Dockerfile（Claude Code 用と Codex 用のみ保存）が含まれず、別に保管したビルド時の保存版を元マニフェストから特定できないため、[OpenCode の比較手順](opencode.md#比較手順と検証範囲)に従い README 比較表には証跡の欠損を注記して掲載する。ケースごとのイメージ ID は2 台の表と同じ。

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 297.3194592430002 | 13 | 17 | 206099 | 8269 | 178752 | ae454d70cbb25fb869f9f8532e3e471dd1ac780384aa6bb904ab001fe436eba4 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 394.661641745 | 15 | 23 | 262286 | 9504 | 235568 | 0f44acda092b744c603c283e661a63639f3c36c93fbb30da6192b1a2690110b5 |
| ALG-001 | pass | graded | 43/43 | 8/8 | 441.985821966 | 18 | 26 | 532365 | 16644 | 477296 | a07f1ccd5e92a6558dc1ea0e759d4a01f9a76eb9a08ce549163c1fefb725cea3 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 576.956469145 | 23 | 38 | 1543583 | 16767 | 1450576 | ced0a1ef939e856eb5284a4034add8eaae62cd3d76c7ce2155f057193d20eba8 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 508.4939543370001 | 20 | 34 | 1237902 | 16277 | 1156816 | 8b7fa9967853172286f68f7319a264f9dd50f62c7d3cbe631421f1c06223b1f7 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 430.2686002690002 | 17 | 26 | 778453 | 11748 | 704608 | 8edd7430c96d974b67be21c51b79fad5aad9e0407a47c54388988b208fde05b6 |
| INT-001 | pass | graded | 40/40 | 16/16 | 784.9810869739999 | 31 | 38 | 1656141 | 26903 | 1575152 | 53264ce5b49e0ebdc26d3639b583f5f0228ffcecc2964c4057518977cf7d9649 |
| INT-001 | pass | graded | 41/41 | 16/16 | 385.95871794699997 | 19 | 18 | 767635 | 11672 | 708912 | 75af88d4687f2ac2eb0b49c9abc52c3e99c543c89629604ae4c7fef7f98fe77b |
| INT-001 | pass | graded | 40/40 | 16/16 | 429.16065298399917 | 26 | 34 | 1189216 | 13390 | 1128848 | ec47ad32ef6967eabce50c90fa6da912b045b7ce9ace2103d903c24759311b7a |
| FEAT-001 | pass | graded | 139/139 | 18/18 | 898.3109797950001 | 28 | 38 | 1928207 | 37205 | 1823504 | 5aea7e78416168e78c4418a122453c805c242f486b0605a48f9ef96b48772b35 |
| FEAT-001 | pass | graded | 147/147 | 18/18 | 909.5038524749998 | 28 | 38 | 2597051 | 40355 | 2472848 | c9517ac98c6615db16da0d1ca982c2f6edd5ba14943f2bce483dabf5dd97093e |
| FEAT-001 | pass | graded | 139/139 | 18/18 | 865.7483832649996 | 38 | 49 | 3929595 | 36094 | 3791760 | 0c4df3ca525d5d118b669c3a12c36b3f6aa3dd8a5568cdbbfcf930b39f686e7e |

## home-deepseek-opencode-parallel-dec

**DeepSeek-V4.1-Flash-1214（DGX Spark 1 台、EXL3 1.55bpw）の並列実行** · 2026-12-19 · OpenCode 2.5.1（隔離 sandbox）。

[1 台の逐次実行](#home-deepseek-opencode-p1-dec) と同じクライアント、モデル、イメージ、入力、資源上限、予算で、同時に実行する試行数だけを変えた。各段階は 4 ケース各 3 試行（計 12 試行）で、2 並列と 4 並列では長いケースから順に投入した。逐次実行を含む 3 段階の計 36 試行がすべて採点に合格し、違反と予算超過はなかった。同時実行数が異なるため、各段階を別の節に分けて記録する。所要時間は段階の開始から終了までの経過時間。

### 1 台・2 並列

12/12 合格、段階の所要時間は 3,967.5 秒。段階の開始は 2026-12-19T02:09:55Z、終了は 2026-12-19T03:16:03Z。

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 268.2991911810004 | 13 | 16 | 213324 | 7540 | 190544 | ab13af22a597e94523a57b8c84c502f405f2c2d4bf5eebb62db0ffeb2e150071 |
| ALG-001 | pass | graded | 41/41 | 8/8 | 382.53568899700076 | 20 | 26 | 349218 | 11233 | 324464 | 698b57dc045178e2b01fc08d76fc99282d65faadf3d4f1b557148058a89c601a |
| ALG-001 | pass | graded | 41/41 | 8/8 | 387.54787046300044 | 18 | 24 | 305487 | 11788 | 277088 | 533e0c131cc10a79d1e6f1afbd78bdb1b978cdb566a6d2f11dd5df64d90c83fb |
| ALG-002 | pass | graded | 130/130 | 11/11 | 817.8734027640003 | 22 | 28 | 1192569 | 19040 | 1121680 | aba35e56a61565b0d6e4ccb10b11a626c00a0f8f97cb48fd86d5c5eb0b895aa6 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 503.79711788500026 | 17 | 23 | 836283 | 9683 | 772560 | 83b9e6751bba809fa714ae3adcb01de5c192a84b5b12a4981824b7c348f187de |
| ALG-002 | pass | graded | 132/132 | 11/11 | 562.0507941979995 | 19 | 26 | 823922 | 13111 | 761168 | be620f02286dae1770456a89adbe3b12504c5c14151ce015b9e33d58ac3891a9 |
| INT-001 | pass | graded | 39/39 | 16/16 | 425.9282448190006 | 15 | 24 | 481775 | 8780 | 431840 | a77df8bb46bd5d15f9d10cf81dde8f4a004e1ac4ab6dcb321f366b10faa58f41 |
| INT-001 | pass | graded | 40/40 | 16/16 | 487.0286472349999 | 16 | 30 | 561034 | 11015 | 516544 | a14e9f699377935505c766fa06190567ae989f15a99ea17ea997a9cdbc57b52d |
| INT-001 | pass | graded | 41/41 | 16/16 | 609.8594479780004 | 25 | 39 | 974787 | 14729 | 916736 | 50ba54050897b8859d7e995da089f6544455e45b186e73eb681b3811f9df3460 |
| FEAT-001 | pass | graded | 142/142 | 18/18 | 1166.8102532420007 | 21 | 32 | 1208868 | 36334 | 1119440 | 9e119b18623134f16a5da9e057e997a696c5701f140fa22714a990386af36862 |
| FEAT-001 | pass | graded | 142/142 | 18/18 | 1193.014530352999 | 18 | 33 | 1166156 | 35955 | 1072016 | 7ba08f1d686aed25b61e67fb2efbfa35b5a42d980a809d5bb9ea66f14404c901 |
| FEAT-001 | pass | graded | 152/152 | 18/18 | 1032.4428818649994 | 25 | 29 | 1403316 | 29899 | 1324752 | 621d66a8d872eb5969ee44b35fa1e898fe58b18b75d1b513346b54be32f2ad21 |

### 1 台・4 並列

12/12 合格、段階の所要時間は 3,749.19 秒。段階の開始は 2026-12-19T03:16:03Z、終了は 2026-12-19T04:18:32Z。

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 576.1269255389998 | 19 | 23 | 424757 | 11599 | 385008 | c30b7bf98b1c21a6a469180174bb890c769f67d1de38fc4ac4fc52b7a456cb60 |
| ALG-001 | pass | graded | 42/42 | 8/8 | 577.7020644889999 | 18 | 22 | 322587 | 11739 | 296384 | 8450f097ae3478b755cde196fbda04c33f5d1339eda0cd0c27aeaad719ff785e |
| ALG-001 | pass | graded | 41/41 | 8/8 | 687.9333090370001 | 27 | 40 | 661577 | 19668 | 624384 | 484f299adbf69fba66626b342a327348ac3bdd22d0b0f8b8223741a3fa357e13 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 1280.4040839209993 | 33 | 42 | 1603784 | 23372 | 1532480 | 29fff6d56d54cb0c478b7ab348e7aa778326e273e922fb5baa8232cdfc887cc6 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 868.3895711910009 | 22 | 32 | 977235 | 13649 | 912304 | 8b9e77c8ede2cfafba8eb5447b9fb78501653769bdc81e33bcf1f985179b6910 |
| ALG-002 | pass | graded | 130/130 | 11/11 | 751.0323672190007 | 19 | 23 | 734225 | 10789 | 682912 | 499e3d09807afebed0b681bed410730c7b5b8cea88806fad1efadcb44979cf44 |
| INT-001 | pass | graded | 39/39 | 16/16 | 1194.979600569999 | 30 | 51 | 1411123 | 17687 | 1336272 | bb7f2924362581902c5755cbe3cf23dc26eade3821b0be4c2b5c204e4c244e7c |
| INT-001 | pass | graded | 40/40 | 16/16 | 906.107015616999 | 26 | 26 | 1122795 | 14144 | 1058912 | 7f291ee6b5a7bf5d919aed7af804ef5d3a06b378f1abfb837adf0005c5969503 |
| INT-001 | pass | graded | 40/40 | 16/16 | 954.1415588230011 | 26 | 32 | 978592 | 17023 | 923728 | 5fc1558b5266e06c5eaf9e31e79a2fb49118fba6c200a4fdd43e932bfa1b4225 |
| FEAT-001 | pass | graded | 143/143 | 18/18 | 1840.7976219270004 | 26 | 38 | 1537733 | 37242 | 1449936 | 39947129c7bb4be8984a308dd8fdfa9ef8275c43222f81203556b4e53e616ef3 |
| FEAT-001 | pass | graded | 139/139 | 18/18 | 2206.860326471 | 25 | 37 | 1784999 | 41706 | 1687072 | 9f310819cad4242e74abcf33ebd745ac4f4be7e6b3a5f330ea9f7626562ebaba |
| FEAT-001 | pass | graded | 169/169 | 18/18 | 2192.393770031 | 25 | 36 | 1626936 | 42242 | 1532704 | 4765707de950f2930e705947d7d15c9baee385e5634e2ab4495b9c4661b07c2f |

## office-deepseek-opencode-parallel-dec

**DeepSeek-V4.1-Flash-1214（DGX Spark 2 台、serving stack v1.4.5）の並列実行** · 2026-12-18 · OpenCode 2.5.1（隔離 sandbox）。

各段階は 4 ケース各 1 試行（計 4 試行）で、1 台の並列実行（各 12 試行）とは分母が異なるため、同じ表に並べない。2 並列は 4/4 合格、段階の経過時間は 1,347.6 秒。4 並列は起動を 20 秒ずつずらした再実行で 4/4 合格、段階の経過時間は 885.5 秒。この 4 並列の再実行では、逐次実行や 2 並列とは異なる保存版の launcher が使われており、egress の準備待ちの確認回数（15 回から 180 回）と CLI 版確認の timeout（30 秒から 180 秒）が延び、起動時の例外を診断用ファイルへ記録する処理が加わっている。最初の 2 並列は 4 試行中 1 試行が合格し、3 試行は agent の起動失敗（`agent_start_failed`）だった。最初の 4 並列は 4 試行とも `agent_start_failed` で、その後の 4 並列の再試行は 1 試行が合格し、3 試行は sandbox の撤去確認失敗（`sandbox_cleanup_failed`）だった。8 並列（4 ケース各 2 試行）は 8 試行中 3 試行が合格し、4 試行は使用量を確定できず（`budget_metrics_missing`）、1 試行は `sandbox_cleanup_failed` だった。これらはいずれも採点済み試行が揃わないため、ここには個別の表を置かない。

### 2 台・2 並列

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 369.8741483670019 | 18 | 26 | 221240 | 6488 | 204592 | 58a4fb5a9e3b0ba9a67236266c05aa5b963c50c613394a3c79330b8ea1c67dae |
| ALG-002 | pass | graded | 132/132 | 11/11 | 477.355496862001 | 14 | 19 | 847735 | 9998 | 770848 | 85a4ea5b2debebfc7fd063ba572c08e4796423d71bd98a66957b2abf06b27a61 |
| INT-001 | pass | graded | 39/39 | 16/16 | 907.2713892450265 | 38 | 51 | 2027150 | 24399 | 1944688 | 4c48f0ea59f35df5aa9fe427da1ad75ee4ab3d2fe18bf6c9ae973a64fc014841 |
| FEAT-001 | pass | graded | 172/172 | 18/18 | 869.137560328003 | 21 | 38 | 1878609 | 36323 | 1767408 | 4878bc6d55e3984ddc6ebe97ded82f528d50597f198ba4428c42192833bc89c4 |

### 2 台・4 並列（起動をずらした再実行）

| Case | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | pass | graded | 41/41 | 8/8 | 483.5229390320019 | 15 | 20 | 190351 | 7773 | 171952 | c248435fe1cdbb0a380db79d0679e8eec62521719da2b7bbdcb8ae805abf4875 |
| ALG-002 | pass | graded | 132/132 | 11/11 | 655.6870711439988 | 11 | 16 | 441761 | 9729 | 392224 | 6788d8bb599434c4cf829d4b5c245e0f5301fc8032e76db05969dbc498c3080b |
| INT-001 | pass | graded | 39/39 | 16/16 | 598.453512912005 | 13 | 21 | 398935 | 7163 | 357824 | 18ee8e2f00387f3b6b484f928f7ed9d809b71f4cf8fe9380bfc4a2f2bc6a71f1 |
| FEAT-001 | pass | graded | 172/172 | 18/18 | 825.0656217949872 | 14 | 19 | 948769 | 27617 | 857104 | 6d7ad8b617138145065b903fcbb6bb144d513d736d1a1ff4a170559118014cc0 |

## home-qwen4-20261219

**Qwen4-35B-A3B（RadixArk/Qwen4-35B-A3B-NVFP4）** · 2026-12-19 UTC · OpenCode 2.5.1（隔離 sandbox）。

DGX Spark 1 台で arm64 イメージを使用。推論は vLLM（最大モデル長 929,792 トークン、MTP3、KV キャッシュ FP8）。要求モデルは全 36 試行で `qwen4`、実応答モデルは採点済み 35 試行で `qwen4`。2 並列の FEAT-001 t2 では実応答モデルを確定できなかった。

各段階は 4 ケース各 3 試行、計 12 試行。候補コンテナの上限は 4 CPU・8 GiB。試行あたりの予算は壁時計 3,600 秒、出力 128,000 トークン、モデルが発行するツール呼び出し 200 回、上流リクエスト 200 回。採点の上限は 1,800 秒。ケースごとのイメージ ID と入力のハッシュは 3 段階で一致した。

3 段階は 2026-12-19T19:08:49Z（2026-12-20 04:08:49 JST）に終了。全 36 試行の内訳は合格 34、採点不合格 1、未採点 1。`—`は採点結果または指標の記録がないことを示す。キャッシュ読取トークンは全試行で未計測。OpenCode 用 Dockerfile の実行時の保存版を元マニフェストから特定できないため、README 比較表にはこの欠損と未採点件数を注記して掲載する。

| Case | Candidate image ID | Egress image ID | Grading image ID |
| --- | --- | --- | --- |
| ALG-001 | `sha256:16cde5a17ecb29240ee1cbaf131d402ccdac72382bf1e87171d1b0ce2b26f293` | `sha256:23afc8b57b4a0f1780eecc8b3200fc75ac768e6fb338cfc6ff916a450358dc4a` | `sha256:23afc8b57b4a0f1780eecc8b3200fc75ac768e6fb338cfc6ff916a450358dc4a` |
| ALG-002 | `sha256:105d6c7c967e91cca82cc47d0b88d6e6ba87017c6e095ff77427c15be2c489b0` | `sha256:b4f02df3ee9f4ef4db81bd3fe5b5a1d62ba992862c7abe0e2f7a6f15130dab57` | `sha256:b4f02df3ee9f4ef4db81bd3fe5b5a1d62ba992862c7abe0e2f7a6f15130dab57` |
| INT-001 | `sha256:9cf49dc774c8fb976f32a984a70e746fc8e7d7d60639c585d1f7168bd1471c34` | `sha256:40b5ce5b6b61cefdbd562c13e9a1a0c45d1d97d40d9b8720b6731fab53c5af76` | `sha256:40b5ce5b6b61cefdbd562c13e9a1a0c45d1d97d40d9b8720b6731fab53c5af76` |
| FEAT-001 | `sha256:b5cc82aced37029d79f5c7d011484412d9e1ef8a74f37bf3774fbac323d649c1` | `sha256:1f6d7ae95db27913c3dbe867baf8119f193815dc19efe5ee1db284dde54ad4d5` | `sha256:1f6d7ae95db27913c3dbe867baf8119f193815dc19efe5ee1db284dde54ad4d5` |

### 1 台・1 並列

12 試行、採点済み 12 件、合格 12 件。2026-12-19T11:53:54Z 開始、2026-12-19T15:24:22Z 終了、経過 12,628 秒。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 41/41 | 8/8 | 429.67160652700113 | 30 | 33 | 589389 | 16958 | — | 5beb0b21e33c4341b1d69bbf06bd1e9ad448cbbeb91b1bcb44e54d9bd6fad3dd |
| ALG-001 | t2 | pass | graded | 41/41 | 8/8 | 725.6361208840099 | 52 | 58 | 1301011 | 30037 | — | 3101aeb02fa934119aedc21d9ae7778019cd0714b615e157f0ee3c36df825227 |
| ALG-001 | t3 | pass | graded | 43/43 | 8/8 | 959.4674152419902 | 52 | 57 | 1800709 | 40018 | — | 4ee320bc22c30d961a9cb8e14951c6ecbc50d3c09f3e42a71f863d14c9a496b7 |
| ALG-002 | t1 | pass | graded | 131/131 | 11/11 | 527.9352514320053 | 21 | 24 | 1080579 | 19276 | — | 42c31badc14e908b19ae7b644bca60c84e6272285855840dbed9c6e906fa49d8 |
| ALG-002 | t2 | pass | graded | 134/134 | 11/11 | 1462.9244193110062 | 53 | 61 | 4996332 | 64920 | — | 8387c8f8718d742bdfd2681764b0a83dd40c0d892fe7c524b2df59395ac51469 |
| ALG-002 | t3 | pass | graded | 133/133 | 11/11 | 1286.3617881560058 | 42 | 51 | 3341862 | 54971 | — | 37ecb01f3e402259665e42bb304cf879ecf0681368bbaee8cb51a0e2886a844f |
| INT-001 | t1 | pass | graded | 39/39 | 16/16 | 584.9534139130119 | 40 | 44 | 1303488 | 21030 | — | 6e5e84a5a778115ad2f0f61e1ad6df81ac32540e4fa153f09e522ed463543fd1 |
| INT-001 | t2 | pass | graded | 40/40 | 16/16 | 1886.2687275089993 | 80 | 98 | 6856647 | 82706 | — | af6bb0544837a0d2414b9620a4ef6d43c4eb57f15aad5c1eefc19d1d213c2db1 |
| INT-001 | t3 | pass | graded | 40/40 | 16/16 | 1486.10547901901 | 62 | 81 | 4405423 | 60925 | — | f87ec74ea1d9f175b2712b7aeeb4535303c5dde53b83d981e965b5f64892be5d |
| FEAT-001 | t1 | pass | graded | 157/157 | 18/18 | 1350.34182921701 | 44 | 57 | 4998348 | 59480 | — | 364d179430f0a0f3c05e83355c17fd7ccad6435e5fd0696786843dad615f3e0c |
| FEAT-001 | t2 | pass | graded | 139/139 | 18/18 | 1106.3858753690001 | 34 | 41 | 2833830 | 54921 | — | 8a0123d000250d02f414aa462d08706866606a04fbbc583d201040165b0b7f7b |
| FEAT-001 | t3 | pass | graded | 139/139 | 18/18 | 821.4142215860047 | 24 | 37 | 1803175 | 35012 | — | b81f3608ea733c2c824fe2eef4085b7ce70323f62898a7ff6792360fbed09bda |

### 1 台・2 並列

12 試行、採点済み 11 件、合格 11 件。2026-12-19T15:24:22Z 開始、2026-12-19T17:35:44Z 終了、経過 7,882 秒。FEAT-001 t2 は使用量を確定できず `infra_error`（`budget_metrics_missing`）で終了した。[採点規約](protocol.md#scoring--failure-and-recovery)に従い、全試行の件数に含め、採点済み件数からは除く。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 41/41 | 8/8 | 1037.351128219001 | 46 | 51 | 2019172 | 37888 | — | 7325e699c17d2fa911128483324bce258d54facf79b3324eed0ac69d9b7d937a |
| ALG-001 | t2 | pass | graded | 43/43 | 8/8 | 1091.4893487010122 | 42 | 48 | 1630534 | 42138 | — | c7099627c8246aa4b4e25a8440ff001a61f9481926cec0db02af0f544df0a695 |
| ALG-001 | t3 | pass | graded | 42/42 | 8/8 | 969.7864886280004 | 51 | 54 | 1827320 | 39389 | — | f96ffc754f4f0a4171faece80bf715d949effd0ee557a72194cfaa5cfe6cc71a |
| ALG-002 | t1 | pass | graded | 132/132 | 11/11 | 1596.3215071390005 | 42 | 52 | 4039083 | 55487 | — | 084b815603fd50d979bcb94ea064e299ef99835cb2cfc9c9412b9eba2fb397e5 |
| ALG-002 | t2 | pass | graded | 134/134 | 11/11 | 1114.0416499120038 | 31 | 41 | 2722209 | 36701 | — | 8e86b0e39a28fce337e9610b1e2ab5a2d12763b6b561daa2b3bd07679d4217cb |
| ALG-002 | t3 | pass | graded | 132/132 | 11/11 | 1128.0328692780022 | 41 | 52 | 3359479 | 41690 | — | 2d956e6888c07d42b354ed23ec9453243351c82d8a840b77eeb9209cc277abe6 |
| INT-001 | t1 | pass | graded | 41/41 | 16/16 | 1472.4823123480019 | 55 | 73 | 3356130 | 50463 | — | 7b1150567582b226e5d9c4660300ca61b6704f74f219fa1a7d76703c4c97d57e |
| INT-001 | t2 | pass | graded | 39/39 | 16/16 | 714.756257237008 | 47 | 56 | 1760136 | 22040 | — | 50850bf6e31022727c54f51319ec4ac9887d7f81191f848eca35259d0a846919 |
| INT-001 | t3 | pass | graded | 39/39 | 16/16 | 2782.3413053179975 | 91 | 101 | 7122105 | 98758 | — | 5d69746f26764da3b49309e75941e33d91255a68aadf3232fd1ed5e9cea8ed56 |
| FEAT-001 | t1 | pass | graded | 154/154 | 18/18 | 976.3823971039965 | 33 | 44 | 1878863 | 33353 | — | 6b2cc11fe9678724ca8bb0cfa51e0a3eca2f61706bfdb3eddf667bf686b8285c |
| FEAT-001 | t2 | infra_error | budget_metrics_missing | — | — | 764.3237004899856 | 26 | — | — | — | — | ce4d2169c7f8a64069c07d7ab29ba5414086ab69039af9e6303efe2426fa2154 |
| FEAT-001 | t3 | pass | graded | 160/160 | 18/18 | 1877.8889949260047 | 60 | 64 | 6571409 | 78849 | — | b2865ff049661d5226e09204f0dc03a9d229777f8caea563f6ce341dccab0a60 |

### 1 台・4 並列

12 試行、採点済み 12 件、合格 11 件。2026-12-19T17:35:44Z 開始、2026-12-19T19:08:49Z 終了、経過 5,585 秒。ALG-001 t2 は `task_fail`。全テストのうち 1 件が不合格で、採点専用テストは 8/8 合格した。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 43/43 | 8/8 | 1341.7688798119925 | 57 | 63 | 2093173 | 41047 | — | 34544b6a0d542a9d2a71c87e90786db3659be5eabc85742d28aaae9c9237d0f6 |
| ALG-001 | t2 | task_fail | graded | 41/42 | 8/8 | 467.7969896900031 | 20 | 25 | 320044 | 14927 | — | 1eb19cd080010350ad1533b0cc36fb9ddd90f4eabfe174e4dc65f5af47294883 |
| ALG-001 | t3 | pass | graded | 43/43 | 8/8 | 1066.9755371380015 | 54 | 63 | 2628040 | 47367 | — | 8ea88fe53348eb90f47df4a8200a57c41a131fe8e413cf88a36fa53f3d87a70e |
| ALG-002 | t1 | pass | graded | 133/133 | 11/11 | 1096.7889847000042 | 32 | 39 | 2382866 | 27746 | — | 105fca12ec53f8602db7226a9d1f44021f23f7cdf54ee5c8373225b75407fdd5 |
| ALG-002 | t2 | pass | graded | 133/133 | 11/11 | 2938.896055089004 | 60 | 72 | 7144203 | 61743 | — | 2ff84916b70009983c7e1f6f6aa0dc11e04d112fedecd5d928b22e71907467a7 |
| ALG-002 | t3 | pass | graded | 132/132 | 11/11 | 921.3325899249903 | 27 | 31 | 1795999 | 24234 | — | 914b022f2f178f33dd2146549e3d43eaa69ff7cb92dcf29662b5a90627c4329f |
| INT-001 | t1 | pass | graded | 39/39 | 16/16 | 1357.7021904819994 | 46 | 60 | 2006988 | 35980 | — | fc1488fc1106a818b592a26bd50c53a08c78b73a65e90abab1fa2610d4035a87 |
| INT-001 | t2 | pass | graded | 39/39 | 16/16 | 2838.9709958680032 | 60 | 80 | 4295265 | 87086 | — | c711897f501cd2d948db8590335c791d9efd5d9bc1f75e0195bfa08ceade553c |
| INT-001 | t3 | pass | graded | 40/40 | 16/16 | 1138.6775134119962 | 49 | 59 | 1906449 | 26641 | — | d02ac768b55f6f65237429eb4a1ce56a7a87327d102b2ea570fbc351854178bf |
| FEAT-001 | t1 | pass | graded | 173/173 | 18/18 | 1740.4279675809958 | 41 | 61 | 4086417 | 53940 | — | 7dcba323b0b8198ccc864005f94221f366b9372779f0ed63915695e33d4735b7 |
| FEAT-001 | t2 | pass | graded | 149/149 | 18/18 | 2645.5803995909955 | 54 | 69 | 6206348 | 85229 | — | 78ecb89560e4c15b5c125864b47e6acd41a6d664c87d3d2c15de731b0ad8b7e7 |
| FEAT-001 | t3 | pass | graded | 166/166 | 18/18 | 1701.8718002069945 | 47 | 56 | 4948599 | 51271 | — | 442e1ab7a54824b51ed0704d91775732d867ffc46d17f6799f6338a33cf740e5 |

## office-vision-opencode-20261220

**DeepSeek-V4-Flash-Vision-Exp（DGX Spark 2 台）** · 2026-12-20 UTC · OpenCode 2.5.1（隔離 sandbox）。

元記録の論理保存先は `opencode-office-vision-20261220/p{1,2,4}/<case>/<run-id>/`。各段階で run ID が `-r2` で終わるものだけを選び、必須4ケース各3試行、計12件ずつであることを確認した。15:39 JST の初回バッチ36件はすべて `agent_start_failed` で、今回の再実行集計には含めない。rawは変更せず非公開に保管する。

要求モデルと全36試行の実応答モデルは `deepseek-v4-flash-vision-exp`。候補は4 CPU・8 GiB、壁時計3,600秒、出力128,000 token、モデル発行tool 200回、上流request 200回、採点上限1,800秒。候補・egress・採点のimage IDは[2 台 Flashの記録](#office-deepseek-opencode-dec)とケースごとに一致する。OpenCode Dockerfileの保存証跡は不完全で、クライアント・コンテナ・cache等の条件差はREADMEに注記する。

1／2／4並列は11/12、12/12、12/12、計35/36合格。全36件が採点済み。1並列 ALG-001 t2 は `task_fail`（全テスト36/40）。平均時間は各試行の `duration_seconds` の算術平均で、段階の経過時間ではない。失敗も含む36件平均は 976.4072071770833 秒（READMEは小数第2位に丸める）。全36件のverify.jsonは元マニフェストのSHA-256と照合済み。採点専用テストは `_grader` スイートを集計し、事前定義件数8／11／16／18との一致を確認した。以下のSHA-256は各run.jsonそのもののhash。

### 2 台・1 並列

12 試行、採点済み 12 件、合格 11 件。2026-12-20T06:40:26Z 開始、2026-12-20T08:55:08Z 終了。平均時間は 673.099592055 秒。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 41/41 | 8/8 | 472.75520233699353 | 30 | 33 | 556138 | 17049 | 523520 | 4e9234d1a6948d2dd6aa9e90caa892cda10d4c5c4452ff00107328e7fac8e6a8 |
| ALG-001 | t2 | task_fail | graded | 36/40 | 4/8 | 224.8238011420035 | 13 | 16 | 124149 | 8578 | 108544 | 21c328d4e6c0a2a0d93a5a8ba97a2fe6d4551e8ae5ed2448d0ffa9a42f27b847 |
| ALG-001 | t3 | pass | graded | 41/41 | 8/8 | 419.3870286750025 | 29 | 31 | 532655 | 16874 | 498688 | 92d8495255ce9fa739276047dce0daab0f37a645f047bf0930a9eec496d57b8c |
| ALG-002 | t1 | pass | graded | 131/131 | 11/11 | 625.6189014920092 | 31 | 34 | 1450531 | 16330 | 1381376 | 32a2fee8a498239805c5dcc01c73be1fcdca4b4d4983aadb13f7d95ed1c1b664 |
| ALG-002 | t2 | pass | graded | 131/131 | 11/11 | 517.4158833690017 | 27 | 28 | 914237 | 15395 | 860672 | d158c7c9f78799b5998d90400a6926dff7e8482f865e65a4e38fdcc90a4a37c3 |
| ALG-002 | t3 | pass | graded | 130/130 | 11/11 | 678.3397857569944 | 35 | 36 | 1458936 | 20978 | 1400320 | b6580c98eabf299e3272a900a68a289ff5bb616d0e065f6ed8d2eeea6de5cc70 |
| INT-001 | t1 | pass | graded | 39/39 | 16/16 | 882.7720470570057 | 49 | 52 | 1904094 | 27533 | 1836032 | a71a3b0ad8e602a9c8442f9c8212e7a5b074b6fc0f5b797ab5db60f2f0d9521c |
| INT-001 | t2 | pass | graded | 39/39 | 16/16 | 684.8952477729908 | 44 | 46 | 1807674 | 22597 | 1740032 | 4731b4e4ea0ef52fdc935ecd246c8bc70e6407593f43c0c54a68e81713397293 |
| INT-001 | t3 | pass | graded | 39/39 | 16/16 | 691.700497525002 | 40 | 48 | 1567912 | 23227 | 1507328 | 717b72b2e1c61345dc33349b8cebe568a863c5c43600d42df1c97fc517b24211 |
| FEAT-001 | t1 | pass | graded | 156/156 | 18/18 | 1090.0363317589945 | 44 | 47 | 4697895 | 39792 | 4546816 | b0139aef7a32fa39a446898a478836589b799668a88e152c45e74079b2f2b83d |
| FEAT-001 | t2 | pass | graded | 158/158 | 18/18 | 924.152711970004 | 35 | 38 | 2476811 | 33624 | 2381056 | ae0050b8db99b50e6e701ed3475a0fc29069150bb07f16d74b0dbe087b48f377 |
| FEAT-001 | t3 | pass | graded | 156/156 | 18/18 | 865.2976658039988 | 37 | 44 | 1489257 | 32797 | 1423104 | 0eaaaa602e6f329344a08cc191d270757b36bca9d5622f1cdd200564e247a71e |

### 2 台・2 並列

12 試行、採点済み 12 件、合格 12 件。2026-12-20T08:55:08Z 開始、2026-12-20T10:23:27Z 終了。平均時間は 854.1737830220845 秒。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 42/42 | 8/8 | 583.6491375950136 | 28 | 31 | 482040 | 17019 | 446464 | 4a72937e0a6fb1e06460082f684dc22950de8ad04ab7afd7aa131c5c2c576119 |
| ALG-001 | t2 | pass | graded | 41/41 | 8/8 | 405.2019233269966 | 22 | 23 | 312315 | 12130 | 287232 | e5026bc1488cd7d1e3fd95f58cf3df8cc4522e2a811b29dc43b573078dae0528 |
| ALG-001 | t3 | pass | graded | 41/41 | 8/8 | 646.4300449619914 | 47 | 50 | 1052325 | 24400 | 1008128 | 51144dd51914370749b7ed677e5201a0b48d3c93d7ad09885b46c85c6d005365 |
| ALG-002 | t1 | pass | graded | 130/130 | 11/11 | 783.6590792380011 | 34 | 34 | 891745 | 18377 | 843776 | 8e065db468e3b16be0c823f688158f865bd7f7332b5af8af401e25d10637d1d0 |
| ALG-002 | t2 | pass | graded | 131/131 | 11/11 | 717.3502899730083 | 28 | 28 | 1033659 | 16819 | 976896 | 8223170ca37a8830a7985d644c72a406c6d8777e043844632890df7c4b501435 |
| ALG-002 | t3 | pass | graded | 131/131 | 11/11 | 729.5663084120024 | 32 | 32 | 1119636 | 17692 | 1067776 | 9aafef7b3c9381c65a63c46e68f33e8d35dfe53918d2735921cbdebb6b8ee5bf |
| INT-001 | t1 | pass | graded | 39/39 | 16/16 | 1062.1717561599944 | 44 | 48 | 1447892 | 23940 | 1392640 | 2c7e286744c9080f75314514c774bad34bb682f3f82eb0f3e652034b148c4fca |
| INT-001 | t2 | pass | graded | 39/39 | 16/16 | 858.727302808009 | 43 | 51 | 1694922 | 21967 | 1635328 | 70bbb1f6d0dfafd418638205d1d687fc7366ac7de746cd58d345734fc7af86bf |
| INT-001 | t3 | pass | graded | 39/39 | 16/16 | 907.6796787439962 | 47 | 53 | 1537747 | 23220 | 1483264 | 2b6f939be48d35ef65b410eb216b5b5b72da9c5a8ee48cf0ffdd787e97b8feb1 |
| FEAT-001 | t1 | pass | graded | 155/155 | 18/18 | 1044.706948356994 | 39 | 38 | 2339963 | 26506 | 2251776 | a8e745ed38779857b753f4d74193497925cca03aceddd201fba5b648dd33d739 |
| FEAT-001 | t2 | pass | graded | 149/149 | 18/18 | 1216.2012631590042 | 37 | 45 | 2564255 | 34174 | 2459136 | d6c1fa4056081e8c939893366f454b41a9200e4b06780936c3cff9af8de43963 |
| FEAT-001 | t3 | pass | graded | 169/169 | 18/18 | 1294.7416635300033 | 36 | 40 | 3140246 | 40561 | 3025408 | 7c86b88d2d56dceb085f8fc36d97f45740689c528edf206f1980d8777d53d898 |

### 2 台・4 並列

12 試行、採点済み 12 件、合格 12 件。2026-12-20T10:23:28Z 開始、2026-12-20T11:39:05Z 終了。平均時間は 1401.9482464541652 秒。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 41/41 | 8/8 | 1079.3069226919906 | 46 | 47 | 1025016 | 22522 | 980224 | 5c0a3cf57dc8a722b37db70e8c0ed56b4efb5dbc41b44741f030dc697c58b03e |
| ALG-001 | t2 | pass | graded | 41/41 | 8/8 | 799.1832467010099 | 25 | 30 | 459241 | 17068 | 424192 | e10262edc5bd56b26b89d995bc4938cf8a9a962643ea83869848b51abe3c1584 |
| ALG-001 | t3 | pass | graded | 41/41 | 8/8 | 523.27379500799 | 35 | 37 | 733754 | 19459 | 695808 | 8a1ca77f46b326bce004197d6d94d569fff05e42175a67df7dd56616a2d8e5be |
| ALG-002 | t1 | pass | graded | 131/131 | 11/11 | 844.4108283370006 | 28 | 32 | 1258211 | 13137 | 1198080 | e99fe9df74ad789f64db540f74352691d3ec4e973ed1f4b393c4ad363d13ba4d |
| ALG-002 | t2 | pass | graded | 131/131 | 11/11 | 1046.8036754290079 | 34 | 38 | 1376913 | 17006 | 1312000 | 5d1be1ca092aef5c0b4ae61645f7d70b16b50c62bb502fc611358fb422014496 |
| ALG-002 | t3 | pass | graded | 130/130 | 11/11 | 1316.614785422993 | 51 | 54 | 3513743 | 24713 | 3419392 | d309748d7a0da5fd96528995cb879981b8c4b9abcc4197408042bb7178df5b01 |
| INT-001 | t1 | pass | graded | 39/39 | 16/16 | 1378.7450353950117 | 42 | 46 | 1177552 | 21562 | 1131264 | 446f2fe2abf9c0cd3cd77765c0d537a72bc28d6e2def82b9224663937da6c01b |
| INT-001 | t2 | pass | graded | 40/40 | 16/16 | 1334.5335192560015 | 49 | 57 | 1641347 | 22281 | 1587712 | 2b2729add3113fc6ead00c04144999ea30b49ca63d03884e4b0e32f4f5d815c8 |
| INT-001 | t3 | pass | graded | 39/39 | 16/16 | 2242.1017303919944 | 75 | 81 | 3554793 | 41395 | 3471872 | 6d858d660cf6ea1b6fe3290b26cb91521ec930f94d93dd8a97aa5f6967a44ec0 |
| FEAT-001 | t1 | pass | graded | 156/156 | 18/18 | 2166.7520392759907 | 37 | 47 | 3570284 | 41563 | 3434752 | 347ba5a6165696dd83eae0ef6ba2b6e7815c6b301bc1af4afe1dd48a1d6ad740 |
| FEAT-001 | t2 | pass | graded | 160/160 | 18/18 | 2133.2416528610047 | 46 | 51 | 3410243 | 39623 | 3297280 | 7fe63b924af91cb359a739388c69e538a7501ed576c9796d01a5596dce9caa91 |
| FEAT-001 | t3 | pass | graded | 170/170 | 18/18 | 1958.4117266799876 | 36 | 38 | 2997411 | 36433 | 2864896 | 324fd8a045fb54f55704bd78f3c8c5d1b07ca4f010010233cfe0c49481d5da77 |

## flashnext-opencode-20261220

**Qwen3.8-Flash-Next（FP4、DGX Spark 1 台）** · 2026-12-20 UTC · OpenCode 2.5.1（隔離 sandbox、native arm64）。

要求モデルは `qwen3.8-flash-next-fp4`（`nvidia/Qwen3.8-Flash-Next-FP4-Local`、TensorFold）。設定記録は context 262144、parallel 4、KV fp8。ここでの1／2／4並列は評価クライアントの同時実行数。全36試行を採用し、再実行・除外・過去バッチとの混合はない。元記録は非公開に保管し、以下のSHA-256は改変していない各 `run.json` のhash。36件の保存hashと照合し、採点済み8件は `verify.json` のhash・判定・全テスト件数・採点入力hashを照合した。採点専用テストは `_grader` スイートを集計し、事前定義件数と一致するものだけを示す。

1／2／4並列は8/12、0/12、0/12、計8/36合格。採点済みは8／0／0件、未採点は4／12／12件（計28件）で、採点不合格は0件。分母は予定試行数を維持し、未採点を解答不合格と扱わない。失敗・インフラエラーを含む36件の `duration_seconds` 算術平均は419.05806220530695秒。段階の経過時間やモデルの正常応答速度とは異なる。

全28件の `infra_error` は `budget_metrics_missing`、`graded=false`、`verify=null`。うち27件はクライアントのログに `provider.internal` / `server_error` の `NoRoom` と再試行終了エラーがあり、agentプロセスはexit 1。推論バックエンド側の障害と判断し、解答の品質不良とはしない。容量不足の具体的原因（メモリ・KV・スロット等）はバックエンド内部ログがなく断定できない。残る1並列 INT-001 t2はagentプロセスexit 0で完了したが、egress応答1件が `incomplete=true`、予算指標が欠損して採点されなかった。これは計測・通信経路の基盤側の問題として扱い、欠損の発生箇所は未特定。chain.logのexit 3はrunnerの状態コードであり、agentプロセスのexitとは区別する。

全36件で実行上限は4 CPU・8 GiB、壁時計3,600秒、出力128,000 token、モデル発行tool 200回・上流request 200回、採点上限1,800秒。候補はネットワーク隔離container、外向き通信はegress経由のモデルAPIのみ、採点はネットワークなし。実応答モデルは採点済み8件で要求モデルと一致し、未採点28件の `agent.sandbox.response_model` はnull。cache読取は採点済み8件で計測、未採点28件は欠損。`—` は欠損で、観測できた部分値による補完はしない。

各試行の保存済みlauncher（sandbox・OpenCode adapter・egress）の実ファイルhashを元マニフェストと照合した。ただしOpenCode Dockerfileの保存版はマニフェストの `files_sha256` に記録されておらず、追跡できない。arm64のケース別image IDは次のとおりで、2台構成とは異なる。クライアント設定・実効tool権限・入力・cache・採点環境の同等性を全比較行にわたり検証した順位表ではない。

| Case | Candidate image ID | Egress / grader image ID |
| --- | --- | --- |
| ALG-001 | `sha256:16cde5a17ecb29240ee1cbaf131d402ccdac72382bf1e87171d1b0ce2b26f293` | `sha256:23afc8b57b4a0f1780eecc8b3200fc75ac768e6fb338cfc6ff916a450358dc4a` |
| ALG-002 | `sha256:105d6c7c967e91cca82cc47d0b88d6e6ba87017c6e095ff77427c15be2c489b0` | `sha256:b4f02df3ee9f4ef4db81bd3fe5b5a1d62ba992862c7abe0e2f7a6f15130dab57` |
| INT-001 | `sha256:9cf49dc774c8fb976f32a984a70e746fc8e7d7d60639c585d1f7168bd1471c34` | `sha256:40b5ce5b6b61cefdbd562c13e9a1a0c45d1d97d40d9b8720b6731fab53c5af76` |
| FEAT-001 | `sha256:b5cc82aced37029d79f5c7d011484412d9e1ef8a74f37bf3774fbac323d649c1` | `sha256:1f6d7ae95db27913c3dbe867baf8119f193815dc19efe5ee1db284dde54ad4d5` |

| 並列 | ALG-001 | ALG-002 | INT-001 | FEAT-001 | 合計 | 採点済み | 未採点 | 平均秒 (n=12) |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 3/3 | 3/3 | 2/3 | 0/3 | 8/12 | 8 | 4 | 1029.74 |
| 2 | 0/3 | 0/3 | 0/3 | 0/3 | 0/12 | 0 | 12 | 138.35 |
| 4 | 0/3 | 0/3 | 0/3 | 0/3 | 0/12 | 0 | 12 | 89.09 |

### Flash Next・1 台・1 並列

2026-12-20T10:36:34Z 開始、2026-12-20T14:02:31Z 終了（マニフェスト）。chain.logの段階経過は12,358秒。各試行の平均は1029.74081277808477秒（n=12）。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | pass | graded | 43/43 | 8/8 | 618.5680680190271 | 42 | 46 | 1450930 | 28140 | 1386019 | 2006a3b9b97d156c6ae7ec8b368485000fdeb78b2727367d265d458bb76495b5 |
| ALG-001 | t2 | pass | graded | 43/43 | 8/8 | 606.8302468339971 | 41 | 45 | 1387178 | 27865 | 1330670 | 975c5a805c3a5dfd46268921075b64062d794cae12e8536c3aaab9ab000b5696 |
| ALG-001 | t3 | pass | graded | 43/43 | 8/8 | 688.9227885539876 | 50 | 55 | 1929174 | 32034 | 1863434 | cdb803fb57da03908aeb3cd0e36656bc0bdc86accaa79462b8269e18ef8f3531 |
| ALG-002 | t1 | pass | graded | 134/134 | 11/11 | 890.4355162110005 | 67 | 75 | 3836002 | 36106 | 3739522 | f3b93562caf5fe85f73b9bf7b045a911ffd24813b4ab4e3ebbbed534fb8f6df0 |
| ALG-002 | t2 | pass | graded | 134/134 | 11/11 | 911.790878609987 | 50 | 53 | 2743920 | 37608 | 2659846 | 6c208334b9b2805f35d19dd967983c0a122af9565f25908e38d44fe2a8af2670 |
| ALG-002 | t3 | pass | graded | 134/134 | 11/11 | 876.1618284999859 | 47 | 52 | 2595705 | 34699 | 2516264 | 816f2a403e5591e2a35c7b5307fd41809a2e425040e404d83c8593eed479479b |
| INT-001 | t1 | pass | graded | 42/42 | 16/16 | 1397.3415288910037 | 86 | 90 | 4781925 | 49927 | 4674254 | 5f86d681c0392b57f7afe09f7cef139b570309404acdb7a6ffa934537e9259a9 |
| INT-001 | t2 | infra_error | budget_metrics_missing | — | — | 1685.578340426 | 95 | — | — | — | — | 310d09c4ec39d604d765b93dfc29213676e62fe719a2d1e31c9e842e0114b006 |
| INT-001 | t3 | pass | graded | 42/42 | 16/16 | 1359.163210344006 | 72 | 84 | 4166205 | 51574 | 4065094 | 1159266f1e3e1c7471f6be13d635f480c9e5faa600f4428507ba2df1ff26dbc8 |
| FEAT-001 | t1 | infra_error | budget_metrics_missing | — | — | 1574.6514591710002 | 51 | — | — | — | — | 5755bc186a5b07e846ef98abae6aed7541acb06474888f27198928b367fa1da6 |
| FEAT-001 | t2 | infra_error | budget_metrics_missing | — | — | 890.5006030380027 | 31 | — | — | — | — | 9715a096463ddef362a391f9d4bf0562033deac186e8d5801ae8c100b0e18543 |
| FEAT-001 | t3 | infra_error | budget_metrics_missing | — | — | 856.9452847390203 | 33 | — | — | — | — | 8294557512b5cc2def5be8bd03e364616ebe64812ea6e92270185bc6e588c354 |

### Flash Next・1 台・2 並列

2026-12-20T14:02:32Z 開始、2026-12-20T14:16:58Z 終了（マニフェスト）。chain.logの段階経過は866秒。各試行の平均は138.34597875658559秒（n=12）。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | infra_error | budget_metrics_missing | — | — | 89.44835782900918 | — | — | — | — | — | f5a9bdb0c39277156839e1ff91f7fd5811762293c3cf966be8ae5e602f504a7b |
| ALG-001 | t2 | infra_error | budget_metrics_missing | — | — | 92.29524099401897 | — | — | — | — | — | 41ff113383f4c4d50dc0f2a0b8258460f36c0aaae146e8f5655db488839d8217 |
| ALG-001 | t3 | infra_error | budget_metrics_missing | — | — | 87.34039107899298 | — | — | — | — | — | 243d3c4f800568eb13d49a1589f061ffd3b3d5c3ea1644cfbd630c0390ee9744 |
| ALG-002 | t1 | infra_error | budget_metrics_missing | — | — | 86.63847965199966 | — | — | — | — | — | 4c15160bded986fc0ebf73577494102336742b8d6eecf444c59bd97f113a411c |
| ALG-002 | t2 | infra_error | budget_metrics_missing | — | — | 86.98427223501494 | — | — | — | — | — | edbaec8279fa991d5fe6520df997191c967087bfb4ff1298dee3b73d403e0d59 |
| ALG-002 | t3 | infra_error | budget_metrics_missing | — | — | 91.3037517349876 | — | — | — | — | — | edc2aaa6e706d46095183caf48147d492206fb399d0a6bfd2bb55c04dd79f398 |
| INT-001 | t1 | infra_error | budget_metrics_missing | — | — | 89.44773747998988 | — | — | — | — | — | 549fcd11a3d8d3f2c534d6d029e688a977b1eb37d61d61929bc52e6053113e4e |
| INT-001 | t2 | infra_error | budget_metrics_missing | — | — | 86.66282045200933 | — | — | — | — | — | 9599ab89bdba9c994e594dec6d2bf88fabe50b51a028cc282a7c90d2e3519415 |
| INT-001 | t3 | infra_error | budget_metrics_missing | — | — | 87.33401339399279 | — | — | — | — | — | d4fba4abdd766d8d76b59cb37633c342d43fc9c1b0bd1f5c1cc8232a0c56fa84 |
| FEAT-001 | t1 | infra_error | budget_metrics_missing | — | — | 437.68022874198505 | 11 | — | — | — | — | 5d4687dbdfdb1153623a62f1cb72c4291f1dd6bedf854bd4a6028c17b5f4dd14 |
| FEAT-001 | t2 | infra_error | budget_metrics_missing | — | — | 314.06640577700455 | 10 | — | — | — | — | 7cf25df8fc5f03d71f4850b1c37d17de27e2fb5368b8fd6b78cc602cef763354 |
| FEAT-001 | t3 | infra_error | budget_metrics_missing | — | — | 110.9500457100221 | — | — | — | — | — | d2d7ea64e013aeb3f7b6c114f1d1dd2d3dc210510956aa7423e5e956b175089a |

### Flash Next・1 台・4 並列

2026-12-20T14:16:58Z 開始、2026-12-20T14:21:33Z 終了（マニフェスト）。chain.logの段階経過は275秒。各試行の平均は89.08739508125048秒（n=12）。

| Case | Trial | Status | Reason | Tests passed / total | Grader-only passed / total | Seconds | Turns | Tools | Input tokens | Output tokens | Cache-read tokens | Run manifest SHA-256 |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| ALG-001 | t1 | infra_error | budget_metrics_missing | — | — | 89.0719189500087 | — | — | — | — | — | 4cdc5136f6d445495236bbf7aaf0279fe2ab2fbe7bf66473dcc93e813213606b |
| ALG-001 | t2 | infra_error | budget_metrics_missing | — | — | 92.38822268901276 | — | — | — | — | — | 734385048b934e3edbd4bb3595b4e298974e2ab2eda86cd88f9908eff8113316 |
| ALG-001 | t3 | infra_error | budget_metrics_missing | — | — | 95.03626093699131 | — | — | — | — | — | 1227f0e0842690e55be3c6169e16b9d4bef0de9410c47f683554bbb30a78ff12 |
| ALG-002 | t1 | infra_error | budget_metrics_missing | — | — | 88.43798965399037 | — | — | — | — | — | 9a94f40a733c71a49f0fe06a8ac225fd8463073a230f6208db21c08afb086e1e |
| ALG-002 | t2 | infra_error | budget_metrics_missing | — | — | 89.19223003200023 | — | — | — | — | — | e4308bc2f9c5ad4163e16728fb7dbe9628d33dccb508f0a018b6011fc5d280e9 |
| ALG-002 | t3 | infra_error | budget_metrics_missing | — | — | 89.68041780299973 | — | — | — | — | — | f2a8a9255364678e90ebddc2a8309db61a9cbd4d452fe095fc960c48bab95054 |
| INT-001 | t1 | infra_error | budget_metrics_missing | — | — | 90.39240050999797 | — | — | — | — | — | 14eaae1145dfbec32d7b5e0519491bd5f794949e55d4f21d7e5fb2ce0cb5202a |
| INT-001 | t2 | infra_error | budget_metrics_missing | — | — | 85.4778911669855 | — | — | — | — | — | 38e71031e64715e3a95c784c6e14321c413f6e96267998ecbc56227be8216968 |
| INT-001 | t3 | infra_error | budget_metrics_missing | — | — | 85.02196876201197 | — | — | — | — | — | 9c9a45b2a0f502bda7bfac5537dcc5a7a3c5db542cc5aa41fee94d3fbf21f314 |
| FEAT-001 | t1 | infra_error | budget_metrics_missing | — | — | 90.12802774400916 | — | — | — | — | — | c8348b656302434fcd82f8bbf0281e9f6f3a660945a0d34ae35453681cdea958 |
| FEAT-001 | t2 | infra_error | budget_metrics_missing | — | — | 90.98549518999062 | — | — | — | — | — | 69c918aaf1092de58d2a0677a5356bcdad6400084459c3174b69c42e562a98c0 |
| FEAT-001 | t3 | infra_error | budget_metrics_missing | — | — | 83.23591753700748 | — | — | — | — | — | f94bec00b39e5e42682261aa8e2244e21091a2c84e01e8efd2ff5509a54ec696 |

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

## v2-python-preview-dec

**Draft v2 Python preview** · 2026-12-18 · six draft cases (FEAT-002, INT-002, INT-003, ALG-003, FEAT-003, ALG-004), one attempt per case per attempt series.

This preview uses a different case set from v1 and grades submissions with a local private verifier instead of the v1 container grading. It is kept here only.

Claude Sonnet 5.5 (Claude Code) was started three times: the initial series and retry1 and retry2. The initial series stopped at agent start in all six cases. In retry2, the runner graded and passed FEAT-002 and INT-003; ALG-003 ended as `invalid_submission` (`edit_outside_editable_paths`, added `starter/__pycache__` bytecode files); INT-002 ended as `infra_error` (`sandbox_cleanup_failed`); FEAT-003 and ALG-004 ended as `infra_error` (`agent_start_failed`). A separate preview summary marks the retry2 ALG-003 submission as passed after its own grading, but the runner record does not grade it.

DeepSeek-V4.1-Flash-1214 (2-node Spark, OpenCode 2.5.1, serving stack v1.4.5) ran in retry2, after the Sonnet retry2 series, and passed all six cases.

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
