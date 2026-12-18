# minecraft-rl

마인크래프트(Java 26.4, 한국어 클라이언트) 화면을 보고 키보드·마우스로 움직이는 에이전트. 나무 한 개 캐기를 PPO로 학습하는 것에서 시작해 엔더 드래곤 처치를 목표로 했다.

기준 시각: 2026-12-18 KST. 결과마다 시작 조건과 누가 조종했는지를 함께 적는다.

## 결과 요약

| 과제 | 조건 | 결과 | 조종 |
|---|---|---|---|
| 나무 한 개 캐기 | 84×84 화면 4장, 행동 6개, PPO 10만 스텝, 새 시작 위치 30곳 | 30/30, 평균 9.3행동 (무작위 0/30, 공격만 3/30) | 학습 정책 (PPO) |
| 조준 보상 추가 | 2만 스텝 시점 비교, 시드 1개 | 78% → 92%, 최종 평균 15.3행동 | 학습 정책 |
| 소 사냥 (BC, DAgger) | 교사 39/60 | 학생 단독 3/30 | 학습 정책 |
| 드래곤 전투 B | 엔드 전투 직전 복제 세이브, 장비 지급 | 처치 1회 (전투 시도 5회째, 2026-12-18 12:18:35) | 스크립트 100%, PPO 0 스텝 |
| 생존 월드 A | run 151부터 이어하기, keep_inventory·낮 고정 등 승계 | 네더, 블레이즈 막대 7, 엔더 진주 6/11 (12-18 15:00, run 221에서 중단) | 스크립트 + 서버 정보 |
| 새 월드 무개입 완주 | 기본 생존 규칙 | 평가 전 | - |

드래곤 B 결과의 시도별 기록, 검증 근거(서버 저장 데이터 dragon_killed 0→1, 1초 체력 기록, 영상), 사람 개입 내역: [results/endB/endB_result.md](results/endB/endB_result.md)

주의: 나무 캐기의 30/30은 드래곤 전투 성공률이 아니다. 드래곤 처치는 미리 적어 둔 스크립트가 모든 행동을 골랐다.

## 특권 정보

정책 입력은 화면이다. 스크립트 구간은 서버 정보(RCON)로 위치·블록·몹 정보를 읽으며, 코드에 PRIVILEGED 주석으로 표시했다. 드래곤 전투에서 읽은 것: 드래곤 위치·자세·단계, 수정 위치, 철창·기둥 블록. 체력 기록(end_fight.py의 watcher)은 채점 전용이다.

## 구성

| 파일 | 역할 |
|---|---|
| train_pixel_ppo.py, mcrl/ppo.py, mcrl/pixel_env.py | 화면 PPO (나무 캐기) |
| train_ppo.py, mcrl/env.py | 좌표 상태 PPO |
| imitate.py | 소 사냥 BC, DAgger |
| nether_round.py, agent_progress.py, mcrl/skills.py | 생존 진행 스크립트 (네더, 막대, 진주, 눈, 스트롱홀드, 드래곤) |
| end_fight.py | 시작 조건 B 전투 실행 + 1초 체력 기록 |
| run_B.sh, restart_endtest.sh | B 마스터 세이브 복원 → 서버 시작 → 재접속 → 녹화 → 전투 |
| record_game.py | 게임 창 녹화 (프레임마다 시각 표기) |
| stall_watch.py | 5분 동안 진전이 없으면 STALL 경고와 화면 저장 |
| docs/presentation/build_six_deck.js | 6장 발표 자료와 대본 생성 |

## 재실행

```
# 서버 준비: server.properties.example 을 서버 폴더에 server.properties 로 복사하고 rcon.password 를 직접 정한다
# 시작 조건 B (엔드 전투): 마스터 세이브 경로는 restart_endtest.sh 의 MASTER
bash run_B.sh B6 2400          # Windows에서는 PowerShell에서 end_fight.py 를 직접 띄우는 편이 안정적이었다
# 시작 조건 A (생존 월드 이어하기)
python -u nether_round.py dragon
python -u stall_watch.py runs/progress/dragon217.log
# 발표 자료
cd docs/presentation && node build_six_deck.js
```

## 큰 파일

저장소에 넣지 않은 것: 학습 체크포인트(runs/, 약 1GB), 원본 녹화(results/**/*.mp4, 약 250MB), 서버·월드 폴더, 백업 세이브. 재현에 필요하면 다음 위치의 파일을 별도 저장소(외장 디스크나 클라우드 드라이브)에 같은 상대 경로로 복사한다.

| 항목 | 로컬 위치 |
|---|---|
| 화면 PPO 체크포인트 | runs/pixel_ppo/best.pt |
| BC 체크포인트 | runs/imit_cow/bc_final.pt |
| B 전투 직전 마스터 세이브 | C:\Reinforce_Agent\backups\world_endB_prefight_master |
| B 처치 직후 세이브 | C:\Reinforce_Agent\backups\world_endB_B5d_killed |
| A 생존 월드 백업 (run 216 후) | C:\Reinforce_Agent\backups\world_survival_A_20261218_1133 |

저장소에는 처치 하이라이트 영상(results/endB/B5d_highlight.mp4, 110초, H.264)과 28초 클립만 넣었다.
