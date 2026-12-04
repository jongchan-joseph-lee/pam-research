# T1. DAS 기초: 빛에서 strain까지, 그리고 파일 하나 읽기

> 기준 문헌: A. Xenaki, P. Gerstoft, E. Williams, S. Abadi, "Overview of distributed acoustic sensing: Theory and ocean applications," *J. Acoust. Soc. Am.* **158**, 801–825 (2025), doi:10.1121/10.0037218 (CC BY).
> 아래 "Eq. (n)"은 이 논문의 식 번호입니다. 실습은 [`notebooks/das/01_open_ooi_file.ipynb`](../../notebooks/das/01_open_ooi_file.ipynb).

이 노트는 노트북을 열기 전에 15분 정도 읽는 교과서 부분입니다. 노트북의 각 셀에는 여기 절 번호(§)가 달려 있어서, 코드를 돌리다 막히면 해당 절로 돌아오면 됩니다.

---

## §0. 한 장 요약

| 질문 | 답 | 노트북에서 확인 |
|---|---|---|
| DAS는 무엇을 재나? | 광섬유 축 방향 **axial strain(축 방향 변형률)** $\varepsilon_{zz}$ 또는 그 시간미분 **strain rate(변형률 속도)**. 압력이 아님 | Step 3 |
| 원시값은? | **differential phase(차분 위상)** $\Delta\Phi$, OptaSense는 $2^{16}$ count $=2\pi$ rad로 저장 | Step 2 |
| count → strain? | $\varepsilon = \dfrac{\lambda_p}{4\pi n \xi L_g}\cdot\dfrac{2\pi}{2^{16}}\cdot\text{count} \approx 2.0\times10^{-13}$ / count | Step 3 |
| 1 Pa 음파는 strain으로 얼마? | 평면파, 축 방향 입사 기준 약 $4\times10^{-10}$ (실제는 결합·입사각에 따라 더 작음) | Step 5 |
| 데이터 모양은? | (channel 32,600) × (time 12,000) 2차원 배열, 60 s, 66.6 km | Step 1–2 |
| 시간축 최대 주파수? | $f_s/2 = 100$ Hz. 펄스 반복률 상한 $f_r \le c_n/(2L_f)\approx1.5$ kHz | Step 2 |
| 공간축 해상도? | 채널 간격 $L_h=2.04$ m지만 실제 해상도는 **gauge length(게이지 길이)** $L_g\approx51$ m | Step 4 |

---

## §1. 측정 원리: Rayleigh backscattering과 φ-OTDR

**1.1 산란.** 단일모드 광섬유(single-mode fiber) 유리에는 제조 시 굳어진 미세한 굴절률 요동 $\delta n(z)$이 있습니다. 빛의 파장보다 훨씬 작은 이 불균질이 **Rayleigh scattering(레일리 산란)** 을 만들고, 그중 일부가 거꾸로 돌아옵니다(**backscatter, 후방산란**). 산란 세기는 $\lambda^{-4}$에 비례하며, 섬유 손실의 대부분(약 0.2 dB/km @1550 nm)이 이것입니다. 같은 산란이 다른 원리로도 쓰입니다.

| 산란 | 주파수 이동 | 민감한 물리량 | 기술 |
|---|---|---|---|
| Rayleigh(탄성) | 없음 | 위상 → strain | **DAS** |
| Brillouin | 약 11 GHz | strain + 온도 | DSTS(분포형 strain·온도) |
| Raman | 약 13 THz | 온도 | DTS(분포형 온도) |

**1.2 OTDR(Optical Time-Domain Reflectometry, 광시간영역반사계).** 레이저 펄스를 쏘고 돌아오는 빛을 시간 $\tau$로 기록하면, 왕복 시간이 거리로 바뀝니다.

$$
z = \frac{c_n\,\tau}{2},\qquad c_n=\frac{c}{n}\approx 2.04\times10^{8}\ \text{m/s}\ (n=1.4682)
$$

펄스 안에서 수많은 산란체가 동시에 빛을 돌려보내므로, 위치 $z$에서 돌아온 장(field)은 산란체 기여의 무작위 합입니다(Eq. 17–18).

$$
\tilde E_b(z) = e^{j\phi_0}\int_{z-L_p/2}^{z+L_p/2} w(z-z_s)\,e^{\,j2k_p(z-z_s)}\,s(z_s)\,dz_s
$$

$w$는 펄스 창(window), $s(z)$는 산란 함수(평균 0, 서로 무상관인 랜덤 과정), $k_p=2\pi n/\lambda_p$입니다. 세기 $|\tilde E_b|^2$만 보면 무작위 얼룩(**speckle, 반점**)이지만, 산란체가 고정되어 있는 한 이 무늬는 **매 펄스마다 똑같이 재현**됩니다. 섬유가 늘어나면 위상만 바뀝니다. 그래서 위상에 민감한 **φ-OTDR(phase-sensitive OTDR)** 이 필요하고, 레이저는 펄스 길이보다 긴 결맞음 길이(coherence length)를 가져야 합니다.

**1.3 PAM 연구자 관점의 비유.** 섬유 전체가 "무작위로 박힌 반사체들의 줄"이고, 펄스 하나가 지나가면서 그 줄 전체의 **스냅숏**을 찍습니다. 스냅숏 사이 간격이 slow time 샘플링입니다(§4).

---

## §2. 차분 위상에서 strain으로 (Eq. 20–26)

**2.1 왜 "차분"인가.** 한 지점의 절대 위상은 레이저 위상잡음과 산란 무작위성 때문에 의미가 없습니다. 대신 거리 $L_g$ 떨어진 두 지점의 후방산란을 서로 간섭시키면 공통 잡음이 상쇄되고, 그 사이 구간의 **광경로 변화** $\Delta L$만 남습니다. 이 기준 거리가 **gauge length(게이지 길이)** $L_g$입니다.

$$
\Delta\Phi = 2k_p\,\Delta L \cdot(\text{strain-optic 보정})
= \frac{4\pi n\xi L_g}{\lambda_p}\cdot\frac{\Delta L}{L_g}
\qquad\text{(Eq. 23)}
$$

- 계수 2: 빛이 왕복(round trip)하므로.
- $\xi$: **strain-optic(Pockels) coefficient, 광탄성 계수**. 섬유가 늘어나면 길이만 늘어나는 게 아니라 굴절률도 줄어 위상 변화가 약 22% 작아집니다. 논문은 $\xi=0.79$, DAS4Whales와 이 저장소 코드는 $0.78$을 씁니다(차이 1.3%).

**2.2 strain 추정식.**

$$
\boxed{\ \hat\varepsilon_{zz} = \frac{\Delta L}{L_g} = \frac{\lambda_p}{4\pi n\xi L_g}\,\Delta\Phi\ }\qquad\text{(Eq. 26)}
$$

OOI 북쪽 케이블 값($\lambda_p=1550.12$ nm, $n=1.4682$, $\xi=0.78$, $L_g=51.05$ m)을 넣으면

$$
\frac{\lambda_p}{4\pi n\xi L_g} = 2.11\times10^{-9}\ \text{strain/rad},\qquad
\times\frac{2\pi}{2^{16}} = 2.02\times10^{-13}\ \text{strain/count}.
$$

즉 **1 rad의 위상 변화 ≈ 2 nanostrain**, 51 m 구간이 약 0.1 µm 늘어난 것입니다.

**2.3 위상 펼치기(phase unwrapping).** 위상은 $[-\pi,\pi)$로 감기므로, 큰 저주파 신호(조석, 표면파)는 연속이 되도록 펼쳐야 합니다. OptaSense는 장비 안에서 펼친 값을 저장하므로 파일의 count는 이미 연속입니다. 그래서 각 채널에 **큰 상수 오프셋**이 남아 있고, 노트북 Step 3에서 채널별 평균을 빼는(**detrend, 추세 제거**) 이유가 이것입니다.

**2.4 strain vs strain rate.** 일부 장비는 펄스 사이 위상 차를 저장해 $\partial\varepsilon/\partial t$를 줍니다(Eq. 27). strain은 입자 **변위(displacement)**, strain rate는 입자 **속도(velocity)** 에 대응합니다. OOI OptaSense 파일은 **strain**(변위 계열)이라 저주파가 강하게 보입니다.

---

## §3. strain과 음향량의 관계 (Eq. 24–25)

**3.1 평면파 하나.** 섬유를 $z$축에 두고, 각 $\theta$(섬유 수직면에서 잰 입사각)로 평면파가 들어올 때 축 방향 변위는 $\tilde u_z = A\sin\theta\,e^{j(\omega_a t-k_a z\sin\theta)}$입니다. 이를 $L_g$ 구간에서 차분하면

$$
\tilde\varepsilon_{zz}
= \frac{\tilde u_z(z+L_g/2)-\tilde u_z(z-L_g/2)}{L_g}
= -jk_a\sin^2\theta\,A\,e^{j(\omega_a t-k_a z\sin\theta)}\;
\operatorname{sinc}\!\left(\frac{k_zL_g}{2}\right),\quad k_z=k_a\sin\theta
\qquad\text{(Eq. 25)}
$$

여기서 $\operatorname{sinc}(x)=\sin x/x$입니다. 세 가지가 보입니다.

1. **$\sin^2\theta$: 지향성(directivity).** 섬유에 수직으로(broadside, $\theta=0$) 들어오는 파는 **보이지 않습니다**. 하이드로폰은 무지향성인데 DAS는 축 방향만 봅니다. 하나는 변위 성분 투영($\sin\theta$), 하나는 겉보기 파수($k_a\sin\theta$)에서 옵니다.
2. **$k_a$: 주파수에 비례.** 같은 변위 진폭이면 고주파일수록 strain이 큽니다(미분이므로).
3. **sinc: gauge length가 공간 창(spatial window).** $k_zL_g/2=\pi m$ ($m=1,2,\dots$)에서 0이 됩니다. 즉 **겉보기 파장이 $L_g$의 정수 분의 1일 때 신호가 사라집니다**: $k_z = 2\pi m/L_g$ (51 m에서 약 0.123 rad/m 간격). 노트북 T3에서 f–k 그림의 노치(notch)로 보게 됩니다.

**3.2 압력으로 환산 (교과서식 감 잡기).** 유체 속 평면파에서 입자 속도 $v=p/(\rho c)$, 변위 $u=v/\omega$입니다. 섬유가 물 입자와 완전히 함께 움직인다고 가정하면, 저주파($k_zL_g\ll1$)에서

$$
|\varepsilon_{zz}| \approx k_a\sin^2\theta\,\frac{p}{\rho c\,\omega} = \frac{p\,\sin^2\theta}{\rho c^2}
$$

$\rho=1025$ kg/m³, $c=1500$ m/s, $\theta=90°$(축 방향)에서 **1 Pa → 4.3×10⁻¹⁰ strain**입니다. 수중음향 단위로 1 Pa는 120 dB re 1 µPa입니다. 참고래 20 Hz 콜의 음원 준위가 약 189 dB re 1 µPa @1 m이므로, 수 km 거리에서 수신 준위 120~130 dB이면 strain은 $10^{-10}$ 근처로 예상됩니다. 실제 해저 케이블은 퇴적물 결합(coupling), 케이블 피복, 해저면 반사 때문에 이 값과 다르며, 이 차이를 보정하는 것이 연구 주제 중 하나입니다(논문 Ref. 30, 63 등).

> 주의: 위 환산은 "자유 유체 속 맨 섬유"의 이상화입니다. 정량 비교에 쓰기 전에 반드시 문헌의 보정 모델을 확인해야 합니다.

---

## §4. 샘플링: fast time, slow time, 그리고 파라미터들

**4.1 2차원 데이터.** 펄스 하나가 돌아오는 동안의 시간축 $\tau$를 **fast time(빠른 시간)**, 펄스와 펄스 사이를 **slow time(느린 시간)** 이라 부릅니다. fast time은 거리로, slow time은 우리가 아는 시간축으로 바뀝니다. 레이더·소나의 합성개구(SAR/SAS) 자료 배열과 같은 구조입니다. 그래서 DAS 파일은 **(channel, time)** 행렬이고, 각 행이 하나의 "가상 센서(virtual sensor)" 시계열입니다.

**4.2 파라미터와 관계식.**

| 기호 | 이름 | 관계 | OOI North (Table II, A·C) |
|---|---|---|---|
| $L_f$ | fiber length(섬유 길이) | $n_h L_h$ | 66.57 km |
| $L_h$ | channel spacing(채널 간격) | fast-time 샘플 간격에서 | 2.042 m |
| $n_h$ | channels(채널 수) | | 32,600 |
| $T_p$, $L_p$ | pulse width/length(펄스 폭/길이) | $L_p=T_pc_n$ (논문 표기) | 250 ns, 51.08 m |
| $L_g$ | gauge length(게이지 길이) | 보통 $L_g\approx L_p$ | 51.05 m $=25L_h$ |
| $f_r$ | pulse repetition freq.(펄스 반복 주파수) | $f_r\le c_n/(2L_f)$, $L_f$는 섬유 끝까지 | 1 kHz (파일명 P1kHz) |
| $f_s$ | output rate(출력 샘플링) | $f_r$를 decimation | 200 Hz |
| $n_t$, $T_{rec}$ | samples, duration | $n_t/f_s$ | 12,000, 60 s |

**4.3 펄스 반복률 상한.** 다음 펄스를 쏘려면 앞 펄스가 섬유 끝까지 갔다 와야 합니다. 그렇지 않으면 두 펄스의 후방산란이 섞입니다.

$$
f_r \le \frac{c_n}{2L_f} = \frac{2.04\times10^8}{2\times 66{,}570}\approx 1.53\ \text{kHz}
$$

그래서 **긴 케이블일수록 관측 가능한 최고 주파수가 낮아집니다**($f_{a,\max}\le f_r/2$). 이것이 논문 V장 "High-frequency signal observation"의 핵심 제약이고, OOI는 1 kHz로 쏴서 200 Hz로 저장했습니다(저장 Nyquist 100 Hz). 고래 20 Hz 콜에는 충분하지만, 범고래 휘슬은 이 설정으로는 불가능합니다.

**4.4 펄스 길이와 gauge length의 타협.**
- 펄스가 길수록 에너지가 커져 SNR은 좋아지지만 펄스 안이 하나의 센서처럼 뭉개집니다.
- $L_g < L_p$이면 간섭하는 두 신호가 겹쳐(상관) 위상 측정이 불안정합니다. $L_{overlap}=\max(L_p-L_g,0)$.
- $L_g$가 길수록 위상–strain이 선형에 가깝지만, 파면이 $L_g$ 안에서 결맞아야(coherent) 하고 공간 해상도가 떨어집니다.
- 그래서 보통 $L_g\approx L_p$로 둡니다. OOI: 51.05 m ≈ 51.08 m.

**4.5 채널 간격 < 해상도.** $L_h=2$ m로 촘촘히 출력하지만 각 채널은 51 m 구간의 평균이므로 이웃 채널은 강하게 상관되어 있습니다. **공간 샘플은 2 m, 공간 해상도는 약 50 m**. 배열 처리(array processing) 관점에서 "센서 32,600개"가 아니라 "겹치는 51 m 센서들의 조밀한 샘플"로 생각해야 합니다.

**4.6 확인 포인트 (직접 계산해 보기).** 논문 Table II는 fast-time 샘플링을 $f_s=c_n/L_h=0.1$ GHz로 적었습니다. 그런데 §1.2의 왕복 관계 $z=c_n\tau/2$를 쓰면 100 MHz 샘플 간격은 $c_n/(2\cdot10^8)=1.02$ m입니다. 2.04 m 채널은 fast-time 2샘플마다 하나라는 뜻일까요, 아니면 표의 관례 차이일까요? $L_p=T_pc_n$ (왕복 1/2 없이)도 같은 관례입니다. 노트북 Step 2 마지막 셀에서 숫자로 확인해 보세요. 정답이 하나로 정해진 문제가 아니라 **문헌마다 왕복 계수 처리 관례가 다르다**는 것을 알아두는 것이 목적입니다.

---

## §5. 데이터 크기와 읽기 전략

- 60 s 파일 하나: $32{,}600\times12{,}000 = 3.9\times10^8$ 값. int16이면 0.78 GB(실제 파일 약 0.85 GB와 일치), float32로 펼치면 1.56 GB, float64면 3.1 GB.
- 맥북 24 GB에서 전체 로드도 되지만, **HDF5는 슬라이싱으로 일부만 디스크에서 읽을 수 있습니다**(`ds[10000:20000:4, :]`). 처음에는 항상 작게 자르고 시작합니다.
- 하루치(1,440 파일)는 약 1.2 TB입니다. 26 TB 전체를 받지 않는 이유입니다.

---

## §6. 노트북을 마친 뒤 스스로 답해볼 질문

1. 파일의 `RawData` dtype과 shape은? (channel, time) 순서인가 (time, channel)인가?
2. 파일명 `P1kHz`, `GL50m`, `Sp2m`, `FS200Hz`와 HDF5 속성의 정확한 값은 각각 얼마이고, 왜 다를까?
3. detrend 전 채널별 평균값의 분포는? 왜 채널마다 다른 큰 오프셋이 있을까? (§2.3)
4. time–space 이미지에서 가장 큰 에너지는 몇 Hz 대역인가? 그것은 음향인가? (힌트: 겉보기 속도 $\Delta x/\Delta t$를 재 보세요. 1500 m/s면 물속 음파, 수십 m/s면 표면 중력파, 수백 m/s면 Scholte파.)
5. 15–25 Hz 대역통과 후 한 채널의 스펙트로그램에서 참고래 콜 간격은 몇 초인가?
6. $\sin^2\theta$ 때문에, 고래 바로 옆(CPA, 최근접점) 채널의 진폭은 큰가 작은가? 합성 데이터로 먼저 예측하고 실제 데이터로 확인해 보세요.

---

## 용어집 (Glossary)

| English | 한국어 | 한 줄 정의 |
|---|---|---|
| Distributed Acoustic Sensing (DAS) | 분포형 음향 센싱 | 광섬유 전체를 연속된 진동 센서로 쓰는 기술 |
| interrogator | 인테로게이터(질의 장치) | 펄스를 쏘고 후방산란을 복조하는 장비 |
| Rayleigh backscattering | 레일리 후방산란 | 굴절률 미세 요동에 의한 탄성 산란 |
| φ-OTDR | 위상 민감 광시간영역반사계 | 후방산란의 위상으로 섬유 변형을 재는 방식 |
| differential phase | 차분 위상 | $L_g$ 떨어진 두 지점 위상의 차 |
| gauge length | 게이지 길이 | 차분 위상의 기준 거리, 공간 해상도를 결정 |
| channel spacing | 채널 간격 | 출력 채널 사이 거리 |
| pulse repetition frequency | 펄스 반복 주파수 | 초당 펄스 수, 시간 샘플링 상한 |
| fast time / slow time | 빠른 시간 / 느린 시간 | 펄스 내 시간(거리) / 펄스 간 시간 |
| axial strain | 축 방향 변형률 | $\Delta L/L$, 무차원 |
| strain rate | 변형률 속도 | strain의 시간미분 |
| strain-optic coefficient | 광탄성(Pockels) 계수 $\xi$ | 굴절률 변화를 포함한 보정 계수 |
| phase unwrapping | 위상 펼치기 | $2\pi$ 불연속 제거 |
| detrend | 추세 제거 | 채널별 평균(또는 선형 추세) 빼기 |
| broadside | 수직 입사 | 섬유에 수직으로 오는 파, DAS 감도 0 |
| speckle | 반점 | 무작위 산란 합으로 생긴 세기 요동 |
| coupling | 결합 | 케이블과 해저/물 사이 변형 전달 정도 |
