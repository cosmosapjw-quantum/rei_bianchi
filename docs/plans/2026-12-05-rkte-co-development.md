# REI_Bianchi RKTE 확장 및 BASS–REC–REI 병행 개발계획

기준일: 2026-12-05, Asia/Seoul. **상태: planned.** 이 문서는 실제 최신 REI 소스와 출판 패키지를 기준으로 다음 구현·계산을 구체화한다. 문서 작성과 구조 검사는 새로운 물리 계산이나 AX 과학적 수용을 뜻하지 않는다. 원래 AX00–AX16의 기록은 **10 accepted / 17, 이번 계획의 수용 증분 0**으로 보존한다.

핵심 순서는 `native 수치 경로 재현·통합`과 `typed 교환 규약`을 병렬로 시작하고, 준비된 실제 producer와 consumer만 공유 경계에서 합치는 것이다. REI의 기존 조건부 초기상태를 쓰는 계산은 새 REC donor나 BASS 전체 계산의 완료를 기다리지 않는다. full adjoint·일반 Bianchi·전체 CMB는 해당 주장을 할 때 필요한 개별 후속 작업이다.

## 1. 실제 기준과 권위

| 구분 | 정확한 대상 | 이 계획의 사용 |
|---|---|---|
| 최종 출판 기준 | `0fbf72b0accc513b4863496e03662475c4302678`, `research/igm-lya-rt-publication-20261202` | 최신 문서·재현 패키지 권위 |
| 바로 전 출판판 | `24110a1bd1d50ea480453bef012ee9eb1e80725b` | 패치·연구 결과는 같은 내용. 후속 1 commit은 contact-sheet의 shear normalization/direct-beam 범위와 PDF·SHA256SUMS를 변경 |
| 실제 native 과학 경로 | `50fa4aeeb506692ce072573abf54fd3b28141fc1` | 출판 replay가 재구성하는 solver pin |
| 선행 통합 Rust | `1232ce90ee4e30faef24a7e35c62f6957bae5bb5` | 이미 publication ancestry 안에 있는 구현, 별도 최신 tip으로 오인하지 않음 |
| 원래 AX 권위 | `research/rei_igm_sync_20261116/GOAL_DAG.json` | 17개 원 ID, 원래 acceptance와 10 accepted 기록 보존 |
| 최신 범위별 결과 | `research/igm_lya_reionization_20261202/upgrade/RESEARCH_STATUS.md` | AX10–AX13의 후속 근거, AX14–16 전체 수용 아님 |
| 기존 입출력 | `docs/REI_RUNTIME_OWNERSHIP.md`, `rust/rei_microphysics/src/bass_ionization.rs`, `igm_state.rs` | 이미 있는 independent owner와 history seam 확장 |
| RKTE 이론 | 최종 REVTeX PDF SHA-256 `c27921611236c10444b1df956643af1a16df671232e0273ca8a83f132ecadf62` | clock·physical measure·weak exchange·memory·mass adjoint |

현재 README/PROJECT_STATE의 오래된 네 microstep 설명과 `research/ACTIVE_DAG_PROGRESS.json`의 선행 spectral 미해결 기록을 최신 publication 결과로 오인하지 않도록 첫머리에서 이 계획을 가리킨다. 역사적 수치·FAIL·원래 결정문은 덮어쓰지 않는다. 특히 mode 8, `vig-imex`, thermal hook, HII Gaunt 교체가 출판 자료에 들어 있다는 사실과 native 기본 경로에 통합됐다는 사실을 구분한다.

실제 원격 repository는 `/home/cosmosapjw/Dropbox/bianchi/rei_bianchi`다. 기존 `/home/cosmosapjw/worktrees/rei-rust-integrated-20261202`와 그 untracked 과거 fixture를 보존한다. 이번 편집·통합용 동결 작업 경로는 controller가 만든 `/home/cosmosapjw/worktrees/rei-rkte-co-development-20261205`이다. 이 문서는 해당 경로를 새로운 과학 결과의 근거로 삼지 않으며, 공개 재현 명령은 특정 사용자 홈 경로에 종속시키지 않는다.

## 2. 물리·단위·소유권 계약

### 2.1 현재 독립 owner

`rust/rei_integrated`는 `rust/rei_microphysics`를 실제 Rust dependency로 사용한다. REI가 H/He 조성, 열에너지, 광자 분포, 외부 source 주입, absorption 및 collision ledger를 소유한다. REC는 같은 우주론·물질 inventory에서 계산된 초기 경계를 제공할 수 있고, BASS는 명시된 기하·관측량과 연결한다. REC의 이후 history를 REI evolution에 계속 주입하는 구조로 바꾸지 않는다. `bass_cr`, `bass_he`, `WU088_HH`를 독립 repo로 다시 만들지 않고 현재 REI의 `he_rct`, `hhe_events`, `igm_rates`, `igm_thermal`, `ff_balance`, `spectral_ff`, `atomic_feedback` 등 실제 owner 안에서 개발한다.

기본 source는 `MD14_Z002_FESC_BB50K_13P6_100_V1`, rate provider는 `AXBI_GRACKLE_3_4_1_CASE_A_POINT_V1`다. source의 실제 정의역은 `zbar=20..4`, `E=13.6..100 eV`, rate의 선택된 온도 정의역은 `1..1e6 K`다. 원래 모델의 Case-A escape, source isotropy, reflection-even 조건과 선언된 finite closure를 유지한다. 모듈 이름이 있어도 모든 물리 채널이 활성화됐다고 판단하지 않는다.

### 2.2 scalar history가 의미하는 것

`xHII`는 H nucleus당 분율, `xHeII,xHeIII`는 He nucleus당 분율이다.

\[
x_e=x_{\rm HII}+f_{\rm He}(x_{\rm HeII}+2x_{\rm HeIII}),\quad
n_e=n_Hx_e,\quad f_{\rm He}=n_{\rm He}/n_H.
\]

`IgmGasState::w_erg_per_h`는 erg/H이며 proper 에너지밀도는 `n_H*w`다. 통합 radiation ledger의 eV/H와 명시적으로 변환한다. 온도는 `w=(3/2) k_B T (1+f_He+x_e)`에서 복원하며, 조성 변화로 인한 입자수 항을 열원과 혼동하지 않는다. neutrals는 complement로 계산하며 clipping하지 않는다.

BASS ionization 파일의 `eta=ln[(1+z_emit)/(1+zbar)]`는 무차원 **e-fold time**이다. conformal time·proper time·directional observed redshift와 다르다. proper seconds, `a`의 normalization과 epoch, 단위 normal `n.n=-1` 대 물리 four-velocity `U=c*n`, `U.U=-c²`를 payload에 명시한다. 한 초기 slice만으로 전체 proper-time history를 만들어내지 않는다. 절대 시간 원점이 donor에 없다면 부재를 기록하고, 실제 공통 배경 적분으로 확인한 상대시계만 연결한다.

`bass_ionization::merge`의 세 owner는 `REC: z>z_high`, `REI: z_low<=z<=z_high`, `continuation: z<z_low`다. high boundary는 REI가 소유하며 REC의 경계 mismatch를 보고한다. `merge_with_physical_tail`은 같은 boundary row와 `z=0`까지의 실제 tail을 받으며 final ionization을 강제하지 않는다. 기존 tanh tail은 여전히 조건부 모델이다.

### 2.3 radiation payload와 event ledger

`transport::Point::ray`가 반환하는 LRS characteristic은 `E=qD`, `D=(a0/a)r`, `dOmega_phys=r^-3 dOmega0`, `Ddot/D=-H-s(3mu_phys²-1)`이다. `q`는 photon covariant-momentum label이며 공간 Laplacian/Fourier eigenvalue가 아니다. photon/H 분포와 dimensionless occupation을 동일 배열 의미로 취급하지 않는다.

광이온화·가열은 각각 `sigma(E)`와 `sigma(E)*(E-chi)`로 spectral 분포를 가중한다. **Bolometric J만으로 spectral feedback를 닫을 수 없다.** 양의 두 분포가 같은 N/U를 가져도 photoionization threshold의 양쪽에 놓이는 질량이 다르면 Γ와 heating이 다르다. 따라서 공유 payload는 energy coordinate, support, angle measure, source birth time, cross-section/provider ID와 omitted tail을 갖거나, 명시된 조건부 SED/closure를 별도 채택해야 한다.

Case-A gas recombination은 한 번만 수행한다. 명시적으로 운반하는 ground continuum은 기존 escape energy를 재배정하며 별도의 recombination/electron removal을 추가하지 않는다. Photoabsorption의 photon loss, ionization, binding energy와 kinetic heat를 하나의 event로 묶는다. FF도 bolometric cooling과 spectral photon energy를 두 번 더하지 않는다. 전체 에너지 residual과 각 exchange leg를 함께 확인한다. 균형 잡힌 source/sink 쌍을 두 번 넣으면 총 residual만으로는 오류를 놓칠 수 있다.

## 3. 원래 AX00–AX16와 새 작업의 대응

새 ID는 병행 개발 묶음이며 원래 AX 노드를 대체하지 않는다.

| 원 ID | 보존할 목표·근거 | 새 작업에서의 위치 |
|---|---|---|
| AX00 | 목표·현재 결과 조사 자체는 과학 결과 아님 | R7에서 기존 count와 문서 pointer 보존 |
| AX01 | 실제 matching donor 또는 명시적 conditional IC | R2 계약, R3 실제 donor join; 기존 conditional 경로 유지 |
| AX02 | 같은 모델·정의역의 rate/thermal provider | R4 source/provider와 spectral exchange |
| AX03 | LRS 기하, `sigma²=3s²`, physical-density-fixed H, q_ref 대 s/H | R2 clock/geometry, R5 실제 observer |
| AX04 | source epoch·support·단일 event owner | R4 emission/absorption/thermal ledger |
| AX05 | 실제 H/He+thermal+radiation driver | R1 native patches, R3 초기 경계, R4 live feedback |
| AX06 | 정의역 내 short FLRW/AXBI interval | R3에서 변경한 handoff의 작은 영향만 검증 |
| AX07 | 전체 지원 구간 zero-shear history | R7에서 재사용; saved history를 convergence로 승격하지 않음 |
| AX08 | 조건부 다섯 signed-shear case 수용 | R7에서 과거 accepted 범위 보존; 새 2-case refined grid와 구분 |
| AX09 | 실제 proper electron/current 기반 receiver | R2 density 계약, R5 opacity |
| AX10 | optional optical/visibility/ray observable | R5, direct beam와 aperture spectrum 구분 |
| AX11 | 원래 floor와 strict 10% signed convergence | R1 실제 개선, R6 추가 receiver error, R7 원래 결정 |
| AX12 | 원래 source/IC sensitivity | R4 해당 모델, R7 matched variants 및 below-floor 처리 |
| AX13 | manuscript workspace/그림 | R7은 기존 근거로 독립 진행 가능 |
| AX14 | 모든 실제 조성·electron·thermal time-ordered products | R7, log-plot zero masking과 reheating 순서 보존 |
| AX15 | 원래 C01–C16에 대한 독립 과학 결정 | R7, 새 full-CMB/adjoint gate를 추가하지 않음 |
| AX16 | AX15 뒤 과학 범위에 맞는 공개 | R7, C17 release 조건 및 새 수용 증분 기록 |

기존 88-node 확장 snapshot이나 BASS의 69-node FBC 완료율을 이 17-node count와 더하지 않는다. 출판판의 scoped AX11/12 개선은 근거로 추가하지만, 문서 편집으로 full AX11/12 acceptance를 선언하지 않는다.

## 4. 실제로 병행할 일곱 노드

### REI.R1 — 출판 패치 재현과 native opt-in 통합

**독립 선행조건:** 동결 REI source와 이미 제공된 패치·fixtures. BASS 전체 baseline, REC handoff 또는 공통 schema 완료가 선행조건이 아니다.

읽을 실제 경로는 `research/igm_lya_reionization_20261202/upgrade/solver/{threshold.patch,README.md}`, `upgrade/vigilode/{rei_vigilode.patch,reproduce.py,README.md}`, `upgrade/thermal/{thermal_hook.rs.inc,rkte_gaunt_table.rs.inc,README.md}`다. 구현 owner는 `rust/rei_integrated/src/{receiver_cells,evolution}.rs`, 해당 crate의 `Cargo.toml`과 원래 microphysics path다.

첫 실행은 제공된 smoke를 새 output directory에서 재현하는 것이다. 이 replay는 256 cells/4096 steps의 지정 source case로, 단순한 scheduler 예제보다 무겁다. 기존 mode 1을 남기고 mode 8을 opt-in으로 통합하며, forced point fallback의 양성·bandwise N/U 보존을 확인한다. IMEX와 thermal instrumentation, HII Gaunt 교체는 각 역할별로 따로 기록한다. Gaunt coefficient의 thermal 교체를 full FF spectral transport로 부르지 않는다.

```sh
cargo test --release --locked --offline --manifest-path rust/rei_integrated/Cargo.toml --lib --tests
python research/igm_lya_reionization_20261202/upgrade/vigilode/reproduce.py REI_REPO NEW_SMOKE_OUTPUT --suite smoke
```

위 대문자 두 인수는 실행 때 지정하는 절대 경로다. Python 3.12+, Rust/Cargo와 replay의 NumPy/SciPy 및 plotting을 실제로 사용하는 경우의 추가 의존성을 기록한다. smoke가 통과해 변경 경로가 동작하면, 해당 원래 AX11/12 결정을 위해 필요한 component ladder만 재사용·재실행한다. `--suite all --workers 2`는 계획 파일을 만들었다는 이유로 자동 실행하지 않는다. 기존 raw 결과를 보존하고 이전 결과와 새로운 실행 결과를 각각 표시한다.

### REI.R2 — 이미 있는 API와 공통 typed schema 연결

공통 `JOINT.C1`의 schema/fixture가 확정되면 REI adapter를 바인딩한다. 그 이전에도 기존 local API 검사와 missing-clock, wrong-inventory, duplicate-endpoint fixture 설계는 진행한다. 구현 경로는 `bass_ionization.rs`, `igm_state.rs`, 새 `tri_repo_exchange.rs`와 해당 integration test다. 새 파일은 아직 존재하는 구현으로 표시하지 않는다.

가장 싼 기존 실행은 다음 네 module test다.

```sh
cargo test --manifest-path rust/rei_microphysics/Cargo.toml --lib bass_ionization::tests
```

현재 테스트는 continuation, owner stitch, helium mismatch, `z_low=0` endpoint를 다룬다. 새 typed record와 physical-tail 범위·support refusal는 해당 API에 맞춘 새 테스트로 보강한다. unknown tail을 zero로 채우거나 부재한 thermal/spectral history를 `xe`로 대체하지 않는다. legacy 출력은 보존하고 shared payload의 version만 새로 도입한다.

### REI.R3 — 실제 REC 초기 slice join

`REI.R2 + REC.R2 + 실제로 준비된 matching donor artifact`가 선행조건이다. REC.R2는 schema capability이며 그 자체로 모든 H/He recombination이 독립 진화했다는 뜻은 아니다. source-conditioned HyRec 원본, Saha/supplied-history 출력과 independent C2G H-only QSS+Tm/neutral-He donor의 provider 분류를 유지한다. 과거 `rec.primordial.rei_boundary.v1`의 비활성화를 이번 계획으로 자동 해제하지 않는다.

실제 `DriverConfig`의 초기 fraction·temperature·`initial_state_id`, `research/r118c2g_owned_history/run_owned.py`, `REC_q0_long.cfg`를 재사용한다. 동일 cosmology, AX01 H/4He inventory, epoch, proper density, three ion fractions와 thermal normalization을 확인한 뒤 초기 row를 한 번 전달한다. REC의 mass ratio 3.97153 대 REI의 4는 `xe` 숫자만 맞춰 숨기지 않는다.

```sh
cargo build --release --locked --offline --manifest-path rust/rei_microphysics/Cargo.toml --example axbi_reionization
```

이후 실제 donor와 native config로 short interval 한 개를 수행해 초기화·ledger 연속성을 확인한다. 전체 `z20->4`나 12개 역사 lane을 무조건 반복하지 않는다. 선언된 conditional 초기상태 대조군은 계속 독립 실행 가능하다. 같은 handoff가 두 repo의 owner를 동시에 바꾸지 않으며 REI의 후속 source/radiation은 계속 REI 소유다.

### REI.R4 — 실제 spectrum과 반응·열 ledger 확장

R1 뒤에 수행하되 새 BASS spectrum의 도착을 기다릴 필요는 없다. 기존 local source와 `atomic_feedback.rs`, `transport.rs`, `evolution.rs`, `spectral_ff.rs`로 작은 source-off/on 비교부터 완성한다. ground continuum의 Case-A 예산, source-age, threshold crossings, FF represented-band/tail, candidate state의 accepted/rejected transaction을 검증한다.

`Nres`, `Ures`, `photUres`, `sourceN/U`, 종별 absorption, recombination/thermal work와 boundary를 기존 ledger에 연결한다. HII continuum coefficient를 교체한 결과와 spectrum 자체를 전파한 결과를 다른 결과로 기록한다. HeIII+HI RCT는 현재 nominal provider 간 17-fold 차이와 미확정 photon-energy moment를 보존하고 thermal source를 발명하지 않는다.

성공 조건은 정해진 물리·에너지 support에서 (i) 같은 event가 조성과 radiation에 한 번씩 연결되고, (ii) native local conservation 기준을 만족하며, (iii) 실제 source/IC 차이를 같은 receiver·clock에서 계산하는 것이다. source model uncertainty는 grid refinement로 제거되지 않는다. spectral feedback가 준비되면 `JOINT.C3`, 실제 dynamic exchange owner는 관련 `JOINT.C4`의 입력이 된다.

### REI.R5 — 지원 history와 BASS 관측량 연결

실제 donor-connected lane의 완료는 R3와 호환 BASS consumer를 필요로 한다. 다만 interface 코딩과 receiver 준비는 기존 conditional fixture로 그 전에 할 수 있다. BASS `X3.2` 교환 경로와 `JOINT.C2`에서 `xe`, proper density, 지원 epoch, conditional tail, source/provider를 일치시킨다. density와 clock을 일치시킨 후 optical depth·visibility를 비교한다.

기존 `optical.rs`, `optical_screen.rs`, `bass_ionization.rs`의 의미를 보존한다. 고정 proper-time endpoint와 고정 observed-redshift endpoint를 같은 비교로 부르지 않는다. native screen의 observer는 `a=0.2`, 즉 mean cosmological z=4이며 today가 아니다. Lyman-alpha direct beam와 finite-aperture diffuse/scattered spectrum도 구분한다. 실제 physical z<4 donor가 없으면 해당 부분만 conditional/open으로 남기고 지원된 REI 구간의 receiver 계산을 완료한다.

### REI.R6 — memory·signed receiver·live adjoint

R1/R4의 선언된 coupled model을 사용해 현재 frozen-history reverse receiver에서 확장한다. 현재 `lambda_j=K_j+A_j*lambda_(j+1)`는 gas와 geometry를 고정한 photon receiver다. 저장된 forward/reverse agreement를 live nonlinear chemistry·adaptive compression의 derivative로 승격하지 않는다.

첫 새 구현은 fixed topology의 짧은 실제 coupled trajectory로 제한한다. gas와 spectrum의 Jacobian, state-dependent opacity/source, initial memory와 cohort birth time을 포함한다. `M δy_dot+K_eff δy=B δtheta`의 adjoint는 `-d(M^T z)/dt+K_eff^T z=ell`; covector `q=M^T z` 표현에는 Mdot를 다시 추가하지 않는다. signed species norm은 cross term을 유지한다. threshold event와 moving support를 미분할 경우 event-time 항과 branch 변화도 명시한다.

새 테스트 경로 `rust/rei_integrated/tests/rkte_response.rs`와 implementation `src/rkte_response.rs`는 **planned**다. 실제 짧은 source/IC perturbation, tangent/adjoint identity와 held-out direct receiver로 확인한다. late-window 성공을 whole-history convergence로 부르지 않는다. 이 노드는 선택적 고급 오차 제어이며 `JOINT.C2/C4`, R3 또는 R7 baseline 원래 목표를 막지 않는다.

### REI.R7 — 원래 과학 목표와 publication의 범위별 마감

기본 선행조건은 R1의 관련 evidence다. 원래 조건부 family를 마감하기 위해 R3, R6, physical z<4 tail, full CMB 또는 전 Bianchi 이론을 새 의무로 추가하지 않는다. 반대로 새 feedback 또는 adjoint 결과를 논문에 사용하려면 그 주장에 해당하는 R4/R6 evidence는 필요하다.

업데이트할 문서는 `research/ACTIVE_DAG_PROGRESS.json`, `PROJECT_STATE.json`의 현재 pointer, 원래 AX 근거 view와 새 결정 기록이다. 각 AX 노드마다 실제 새 근거, 보존한 원래 acceptance, 추가 admission 여부를 따로 적는다. 기존 다섯 case의 그림과 publication의 두 background 고해상도 수치 비교는 서로 다른 grid 범위를 유지한다.

H/He neutral/ion/electron 상태와 Tm을 실제 proper time 순으로 보존한다. reheating이 있을 때 T를 정렬해 history를 바꾸지 않으며 log plot의 zero는 mask하고 작은 수로 clipping하지 않는다. 원래 C01–C16에 대한 독립 결정 한 번이 AX15의 역할이고, 해당 범위에 대해 AX16/C17 공개를 이어간다. 단순 조판·manifest 갱신은 completion 증가가 아니다.

## 5. 공유 DAG의 join과 실행 자원

| 실행/완료 구간 | REI 의존성 | 다른 repo와의 접점 |
|---|---|---|
| 즉시 native work | R1 | 없음. BASS/REC 각각의 native 준비와 병행 |
| 공통 계약 | R2 완료는 JOINT.C1 | JOINT.C1도 BASS 전체 baseline 없이 준비 가능 |
| 초기상태 handoff | R3는 R2 + REC.R2 + 실제 donor | producer/consumer fixture 일치 후 join |
| local spectral feedback | R4는 R1 | 이후 JOINT.C3/C4의 해당 입력 |
| history/observable | R5는 actual lane에 R3 | X3.2/JOINT.C2 호환 consumer |
| advanced response | R6는 R1/R4 | 선택적 JOINT.C6·목표별 오차제어 |
| 원래 목표 결정 | R7은 R1의 관련 결과 | history-only 제품을 모든 spectral/adjoint 완료와 묶지 않음 |

BASS controller가 전체 edge와 공통 node를 소유하고, 각 repo의 worker는 자신에게 할당된 파일만 쓴다. 현재 proper-time integration은 CPU Rust가 소유하며 한 trajectory의 시간단계는 순차적이다. ZERO/PLUS 등 독립 case만 기존 제한 안에서 병렬 실행한다. 문서 조사·계약 fixture와 과학 실행이 같은 파일을 동시에 수정하지 않도록 repo당 한 writer를 유지한다.

GPU는 이미 승인된 물리 operator와 accumulation을 그대로 비교할 수 있는 구체 경로가 생겼을 때 독립 가속 작업으로 다룬다. 이번 계획에 GPU 경로가 있다고 가정하거나 새로운 prerequisite로 넣지 않는다. 같은 workload·precision·physics와 확인된 결과 없이 speedup 또는 CPU 대체를 주장하지 않는다.

## 6. 수용 기준의 실제 범위와 멈춤 조건

AX11의 원래 finer-reference/active-mask/strict `<0.1` 기준과 좌표별 floor를 유지한다. 고정 a에서 문서화된 값은 fraction `1e-7`, electron `1.243904055128545e-7`, T `0.01 K`지만 fixed-t와 field별 원문 자료를 실제로 읽어 적용한다. spectral·temporal·mixed error를 같은 mask에서 분리하고 diagonal pass로 각 component를 대신하지 않는다.

native conserved source N/U, gas/photon energy, screen `1e-12`, point fallback은 서로 다른 검사다. 하나의 epsilon으로 합치지 않는다. source support·atomic model, numerical grid, time integrator, interpolation, roundoff, runtime/fixture 누락을 서로 다른 실패 원인으로 기록한다. CSV byte identity는 source/replay provenance에 유용하지만 숫자 output의 과학적 동등성은 해당 원래 residual·observable 기준으로도 판단한다.

이번 판에서 `prior finite evidence`는 다음으로 제한된다. publication은 threshold bands와 IMEX의 지정 grids/cases에서 active signed response를 해소했고, source fesc 0.25 대 0.20 및 초기 T 20 K 대 약 8.10 K의 matched refinements를 보고한다. warmer-IC/shear double difference가 모두 floor 미만이면 상대수렴은 **측정 불가**다. 이는 0% 오차나 보편적 PASS가 아니다. 전체 AX count는 그대로 10/17이다.

구현이 알려진 조건부 결과를 산출하면 해당 next action으로 진행한다. 실제 결함이 있으면 원인을 고정해 한 번의 작은 수정과 해당 regression을 수행한다. adjacent physics·형식 검증을 끝없이 더해 이미 가능한 native 실행을 막지 않는다. 원래 과학적 claim을 통과시키지 못한 경우에도 지원된 범위의 결과와 명확한 next calculation을 남긴다.

## 7. 이 계획에서 실제로 만든 것

`docs/dossier/Dossier_XV_REI_RKTE_Extension.tex`는 stoichiometry, photon/thermal energy, covariant clock, anisotropic characteristic, spectral nonclosure, retarded kernel, epoch ownership과 finite-system adjoint를 실제 source consumer에 연결한다. companion `REI_NODES.json`는 동일 7개 작업을 machine-readable 형태로 제공한다. 새 physics gate, solver 결과 또는 original-node acceptance를 만들지 않는다. 조판·JSON 구조 검사는 문서/계획 산출물에 대한 검사로만 기록한다.
