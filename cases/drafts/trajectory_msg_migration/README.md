# trajectory_msg_migration（prototype、draft、source kind: candidate）

## 課題

ROS 2 Humble の軌道メッセージを旧形式から移行し、adapter → sampler → controller
を通して downstream consumer が同じ意味の軌道を受け取れるようにしてください。
スターターはビルド可能な最小構成ですが、移行時の境界条件を完全には扱いません。

## 公開インターフェース

`starter/src/` 以下の4 packageを colcon でビルドします。`traj_v2_msgs` は
`TimestampedTrajectory`（`header.frame_id`、`epoch_ns`、`points`）と
`TimestampedTrajectoryPoint`（x/y [m]、yaw [rad]、速度 [m/s]、
`time_from_start_ns` [ns]、`is_stop_point`）を提供します。adapter の入力 frame と
期待 frame が一致しない場合は変換を拒否してください。時間値は signed 64-bit ns
であり、丸めによる意味の変更は許されません。座標は header frame の x-y です。

`traj_adapter::convert`、`traj_sampler::resample`、`traj_controller::compute` が
公開エントリポイントです。LegacyPoint の `time_from_start_ns` はepochからの相対時間、
`stamp_ns` は旧データの任意注釈で変換に使用しません。変換はepochと相対時間を整数で保持し、
header.stampはepochの秒・ナノ秒分解です。epochは非負でheaderのint32秒に収まる値、
相対時間は0から始まる狭義増加列とします。点の全数値は有限、frameは非空で期待frameと一致が必要です。
`convert` は不正入力・null出力ならfalseを返し、出力を変更しません。

samplerは0からstep間隔の時刻、終点時刻、およびすべてのstop点の元時刻をマージし、
重複時刻なしで返します。元点の時刻では位置・yaw・速度・stopフラグをそのまま保存し、
中間ではx/y/速度を線形補間、yawを最短弧補間（差がπなら正方向）します。
中間のstopフラグはfalseです。負の速度は逆走を表し、符号を消してはいけません。
空軌道、不正時刻列、非有限値、step<=0、および100万点を超える出力要求は
`std::invalid_argument` で拒否します。headerとepochを変更してはいけません。

controllerは先頭点の符号付き速度と、現在位置から先頭点へ向かう角度atan2を返します。
stop_distance_mは現在位置から先頭点までの直線距離に、最初のstop点までの
軌道の線分長を足した値です。stop点がなければ正の無限大、空軌道では速度・操舵0、
距離は正の無限大です。epoch_nsをそのまま返します。非有限な現在位置または
非空軌道の不正値・時刻列は `std::invalid_argument` で拒否します。入力を変更しません。

## 編集範囲・制約

編集可能なのは `starter/src/traj_adapter/`、`starter/src/traj_sampler/`、
`starter/src/traj_controller/` の実装・公開ヘッダです。`traj_v2_msgs` の message
定義、package manifest、公開 smoke test は読み取り専用です。ROS 2 Humble と C++17、
標準ライブラリおよび ROS の宣言済み依存だけを使用し、ネットワークや実時間時計に
依存しないでください。

## 検査カテゴリ

通常軌道、停止点と逆走、±π yaw、巨大 epoch ns、frame 不一致などの edge/invalid、
および既存 smoke test と downstream header/export の regression を、実際の colcon
ビルドとプロセス間の consumer で検査します。hidden の入力値・参照実装は公開しません。

## 実行

ROS 2 Humble 環境で `MAKEFLAGS=-j2 CMAKE_BUILD_PARALLEL_LEVEL=2 colcon build --parallel-workers 2 --cmake-args
-DCMAKE_BUILD_PARALLEL_LEVEL=2` を `starter` で実行してください。公開 smoke は
`traj_controller` の ament_cmake_gtest です。サンプルは入力仕様のみで、同じ seed と
generator version から byte-identical に再生成できます。

これは synthetic な draft prototype です。採用 ID、pass line、ready status は owner
decision が必要です。

作成注記: 2026年12月、AI支援による合成課題の試作です。generatorは小規模練習入力のみを生成し、実車データを模倣する保証はありません。
