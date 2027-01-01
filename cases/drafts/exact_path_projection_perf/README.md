# exact_path_projection_perf（ALG-005 仮、draft prototype）

長い折れ線への最近傍射影を、正確性を維持しながら高速化してください。
公開スターターは標準ライブラリだけのC++17実装で、全線分を走査します。
公開smokeはこの未最適化starterで合格し、採点合格を意味しません。

## インターフェース

`include/path_projector.hpp` の `exact_path::ExactPathProjector` が入口です。

- `set_path(const std::vector<Point>& points)`：2点以上の順序付き折れ線を設定。
- `update_range(std::size_t start_idx, const std::vector<Point>& new_points)`：
  指定頂点から同数の頂点を置換。点数は変えません。境界の隣接線分と後続の累積長にも反映してください。
- `project(double x, double y)`：全線分中の厳密な最近傍を返す。
- `project_near(double x, double y, std::size_t hint_seg)`：hintは加速のヒント。
  hintが真の最近傍から離れていてもprojectと同じ結果が必要です。
- `relocalize(double x, double y)`：過去のqueryやhintに依存せず全線分の最近傍を返す。

Pointはdoubleのx/y、単位m、全点とqueryは同じ右手系の平面座標です。
座標は有限かつ絶対値10億m以下。Projectionは `seg,t,px,py,d2,s` を返します。
segは0始まり線分番号、tは線分内の[0,1]、px/pyは射影点[m]、d2は二乗距離[m²]、
sは先頭頂点から射影点までの弧長[m]です。ゼロ長線分ではt=0。
距離が厳密に同じ場合は最小seg、さらに最小tを選びます。許容誤差で同点を拡大しません。
線分番号は厳密一致、浮動値はbinary64の独立全走査と絶対・相対誤差1e-9で比較します。

### 線分ごとの計算式（規範）

最近傍、同点、segは、starterの次の式をbinary64で記述順に評価した結果で定義します。
`best.d2`は+∞から始め、線分番号iの昇順に比較します。`prefix_[0]`は0、
`prefix_[i + 1]`は`prefix_[i] + std::hypot(dx, dy)`（線分iのdx、dy）です。

```cpp
const auto a = points_[i], b = points_[i + 1];
const double dx = b.x - a.x, dy = b.y - a.y, length2 = dx * dx + dy * dy;
const double t =
    length2 == 0
        ? 0
        : std::clamp(((x - a.x) * dx + (y - a.y) * dy) / length2, 0.0, 1.0);
const double px = a.x + t * dx, py = a.y + t * dy;
const double ex = x - px, ey = y - py, distance2 = ex * ex + ey * ey;
if (distance2 < best.d2)
  best = {i, t, px, py, distance2, prefix_[i] + std::sqrt(length2) * t};
```

共有頂点へ射影する場合でも、線分iの`t=1`と線分i+1の`t=0`では`distance2`が丸めで
異なることがあります。このとき選ぶのは計算値が小さい側で、ビット単位で等しい場合だけ最小segです。
数学的に等価な別の式への置き換え、FMA縮約、`-ffast-math`は結果を変えるため使えません
（`starter/CMakeLists.txt`は`-ffp-contract=off`を指定します）。
枝刈りをする場合も、この式の`distance2`で全走査と同じ線分を選ぶ必要があります。

空・1点path、未初期化query、NaN/無限大/範囲外座標、空update、範囲外update、
範囲外hintは `std::invalid_argument`。不正な更新後は直前のpathを保持してください。
queryは入力とpathを変更せず、set_pathは前のpathを完全に置換します。

## 編集範囲・制約

編集可能は `starter/include/path_projector.hpp` と `starter/src/path_projector.cpp`。
公開メソッドのシグネチャとPoint/Projectionを維持し、内部表現は変更可能です。
`starter/test/` と `starter/CMakeLists.txt` は読み取り専用。
C++17標準ライブラリのみを許可し、外部ライブラリ、ネットワーク、実行時ダウンロードは禁止です。

```sh
cmake -S starter -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
ctest --test-dir build -j2 --output-on-failure
```

## 検証カテゴリと性能

通常形状、長い線分、重複頂点、hairpin、loop、遠距離再ローカライズ、部分更新、
異常入力、公開smokeの回帰を検証します。入力は50,000点以上と多数query・部分更新を含みます。
正確性の合格が必須で、近似探索や更新を反映しない実装は不合格です。
性能は構築・更新・queryのCPU時間を同じ環境の決定的校正プローブで割った比率と、
peak RSS KiBで検査します。上限の正式採用はowner確認待ちです。

generator versionとseedでバイト一致の入力を再生成できます。practice seed 7・19は入力のみです。
小規模練習形状は実際の交通・車両の分布を保証しません。
参照実装や非公開採点データは公開リポジトリに含めません。
作成注記: 2026年12月、AI支援による合成課題の試作。source.kind=candidate、ready昇格はしません。
