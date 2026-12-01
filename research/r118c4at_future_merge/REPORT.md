# REI R118-C4AT 결과
## Native AX11
C4AS exact checkpoint에서 ZERO/PLUS 각각65536 accepted,0 reject. 총131072 신규 steps와393222 ledger gates를 확인했다. 종료 a는0.10213114438748308 /0.10157430308181518이며 original a=.2 endpoint는 열려 있다. 원래1001-query grids 중 T0/T1/T2 common samples가 각clock224에서261로 증가했다. x_HII signed response D12 최대값은 fixed-a1.73421678e-8,fixed-time1.06813785e-8,원래floor 위 상대값 최대2.20466%/1.32753%. Full individual trajectories의 차이와 별개다.
## 미래 단계 packet 압축
native provider와 chemical_stage를 유지하고 다음 두 half-step의 실제 연산 순서 [E,E*r1,(E*r1)*r2]에 맞추어 threshold class와18 rate/heat features를 검사했다. Parent review가 지적한 collapsed-ratio1ulp counterexample을 회귀검사에 넣었고 최초 결과/바이너리를 first_direct_ratio에 보존했다.
4096-span128/256/512에서38개 coupled rows를 계산했다. ZERO256의 uncompressed98688 packets에 대해 eps1e-6 future 압축은664 packets, Δx_HII=-1.57929225e-14,ΔT=-1.00772013e-9K. PLUS는696 packets. 같은 subdivison timing일 뿐 matched-error speed 결과가 아니다.
이 smooth history에서 forecast partition은0회였고 current6/future6는 동일한 물리결과와 packet 수였다. 별도65536-span256분할6rows를 실행했다. 각case stock48/source24 crossing opportunities는 있었지만 realized within-class forecast split은 여전히0이었다. ZERO의 packet84222/current800/future672,PLUS84096/680/700이며 Δx~2e-13,ΔT~1.2e-8K. 현재 history에서 guard가 오차를 줄였다는 주장은 성립하지 않는다. Native-provider constructed crossing과 binary64 equality 회귀에서는 guard의 역할을 확인했다.
4096-span uncompressed128→256→512의 x와T 차이비는 약2로 이 구간 BE시간 오차와 일관된다. 원래 전체 이력의 수렴 차수나 전역 오차 보장은 아니다. source16→32 변화는 약1.37e-8 in x,7.87e-4K in T로 compression error보다 크다.
## 독립 연구: helium convention
R153의 REC fHe0.081884162234217과 AX08 fHe0.081301351709515 차이에 대해 실제4case×1001 abundance rows의 frozen-state charge sensitivity를 계산했다. xe=xHII+fHe(xHeII+2xHeIII), charge residual≤2.22e-16. ZERO fixed-nH conditional z20→4 sampled Thomson depth 변화는1.77300937e-5,기준0.0319681673의0.0554617%. 고정mass density와 같은mass ratio를 가정한 별도 민감도 적분은-3.81375782e-5로 고정량에 따라 부호도 달라진다. 새로운 composition에서 화학을 다시 푼 결과로 해석하지 않는다.
모든 clock은 pinned non-tilted AX08의 baryon proper time이고 각case z20에서 시작하는 elapsed time이다. Saved ne,nH,xe는 각각 ln(a) 선형보간되어 ne=nH*xe가 interpolation 후 최대1.865e-9 relative만큼 달랐다. 이를 수치기준을 넓혀 숨기지 않고 interpolation-product commutator로 분리했다. ZERO의 stored-density와 charge-reconstructed-density tau차이는-2.3693e-12이다.
## 남은 의무
원 AX11 node는 PARTIAL_ADVANCE_NOT_ADMITTED,completion delta0. Full endpoint·전체 refinement·initial frequency/angle·비선형 누적오차가 남아 있다. 미래 partition이 실제로 발동하는 물리 영역과 adaptive horizon은 다음 판별대상이다. 이번 bounded extension 이후 추가 sweep는 하지 않았다. VigilODE/htt_base의 positive conservation, 오류항 분리, stage/clock ownership 방법을 사용했으며 외부 integrator 호출이나 native BE 교체는 없었다.

## C10 종료

C9 parent review는 38+6 diagnostic rows, 두 실행파일 bytes, 원래 native continuation과 charge/clock 해석을 확인하고 SCOPED_ACCEPT_WITH_ORIGINAL_NODE_OPEN으로 판정했다. R1–R10 후 C1–C10의 이번 연구 loop를 이 C10 metadata commit으로 닫는다. 원래 AX11의 admission은 열려 있다. Canonical research/ACTIVE_DAG_PROGRESS.json을 이번 delta로 연결하고 원래 AX11 evidence에 backlink 하나를 추가했으며 acceptance와 completion flag는 그대로다. 다음 입력과 미해결 의무는 NEXT.md, 단계별 push 증거는 coordinator REI.jsonl에 있다. C10에서는 새 simulation이나 삭제를 수행하지 않았다.
