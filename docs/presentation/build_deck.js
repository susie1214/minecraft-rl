// Builds minecraft_rl_presentation.pptx from results/ in this repository.
// Run: npm install && node build_deck.js   (optional env: DECK_PRESENTER, DECK_OUT)
// Pixel-track slides read results/pixel_ppo/log.jsonl and results/pixel_ppo/eval.json; if they are missing the
// slide says the run has not finished instead of showing numbers.
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.join(__dirname, "..", "..");
const FIG = (f) => path.join(ROOT, "results", "figures", f);
const RES = (f) => path.join(ROOT, "results", f);
const ASSET = (f) => path.join(__dirname, "assets", f);
const exists = (p) => fs.existsSync(p);
const jsonl = (p) => (exists(p) ? fs.readFileSync(p, "utf8").trim().split(/\r?\n/).filter(Boolean).map((l) => JSON.parse(l)) : []);

const NAVY = "1E2761", BLUE = "257DE0", ORANGE = "F47230", GREEN = "00A37A", GREY = "8A93A6";
const INK = "1F2430", MUTED = "5B6170", LIGHT = "F3F5F9", TINT = "E8F0FC", LINE = "D9DEE7", WHITE = "FFFFFF";
const FONT = "Malgun Gothic";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = "마인크래프트 에이전트 구현";
pres.author = "susie1214";

pres.defineSlideMaster({ title: "COVER", background: { color: NAVY }, objects: [] });
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { image: { x: 0.6, y: 1.42, w: 12.13, h: 0.05, path: ASSET("divider.png") } },
    { text: { text: "강화학습 개인 프로젝트 · 마인크래프트 에이전트", options: { x: 0.6, y: 7.02, w: 6, h: 0.3, fontSize: 10, color: MUTED, fontFace: FONT, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.13, h: 0.62, fontSize: 28, bold: true, color: NAVY, fontFace: FONT, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.95, w: 12.13, h: 0.4, fontSize: 15, color: BLUE, fontFace: FONT, margin: 0, valign: "middle" }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.55, h: 0.3, fontSize: 10, color: MUTED, fontFace: FONT, align: "right" },
});

function content(section, title, kicker) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  s.addText(kicker, { placeholder: "kicker" });
  return s;
}
function card(s, x, y, w, h, fill = LIGHT) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08 });
}
function heading(s, text, x, y, w, color = NAVY, size = 17) {
  s.addText(text, { x, y, w, h: 0.42, fontSize: size, bold: true, color, margin: 0, isTextBox: true, valign: "middle" });
}
function bullets(s, items, x, y, w, h, size = 15) {
  s.addText(items.map((t, i) => ({ text: t, options: { bullet: { indent: 14 }, breakLine: i < items.length - 1 } })),
    { x, y, w, h, fontSize: size, color: INK, margin: 0, valign: "top", paraSpaceAfter: 9, isTextBox: true });
}
function tag(s, text, x, y, color, w = 1.1) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.32, fill: { color }, line: { color }, rectRadius: 0.06 });
  s.addText(text, { x, y, w, h: 0.32, fontSize: 11, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
function badge(s, n, x, y, color = BLUE) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color }, line: { color } });
  s.addText(String(n), { x, y, w: 0.5, h: 0.5, fontSize: 15, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
function caption(s, text, x, y, w) {
  s.addText(text, { x, y, w, h: 0.35, fontSize: 11, color: MUTED, margin: 0, isTextBox: true });
}
const head = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY } } });
const TABLE = { fontSize: 13, fontFace: FONT, color: INK, border: { type: "solid", pt: 0.75, color: LINE }, margin: 0.07 };

// pixel-track results (may not exist yet)
const pixLog = jsonl(RES("pixel_ppo/log.jsonl"));
const pixEps = pixLog.filter((r) => "episode" in r);
const pixUpd = pixLog.filter((r) => "update_at_step" in r);
const pixEval = exists(RES("pixel_ppo/eval.json")) ? JSON.parse(fs.readFileSync(RES("pixel_ppo/eval.json"), "utf8")) : null;
const pixVideo = ["pixel_ppo/eval_ppo_00.mp4", "pixel_ppo/train_last.mp4"].map(RES).find(exists);
const pixDone = pixEval !== null;

// 1 cover ---------------------------------------------------------------------
pres.addSection({ title: "표지" });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "표지" });
  s.addText("강화학습 개인 프로젝트", { x: 0.9, y: 1.7, w: 11, h: 0.5, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText("마인크래프트 에이전트 구현", { x: 0.9, y: 2.25, w: 11.5, h: 1.1, fontSize: 46, bold: true, color: WHITE, margin: 0, isTextBox: true });
  s.addText("실제 게임 화면을 보고 키보드·마우스로 나무를 캐는 PPO 에이전트", { x: 0.9, y: 3.4, w: 11, h: 0.5, fontSize: 20, color: "DCE6F7", margin: 0, isTextBox: true });
  s.addImage({ path: ASSET("divider.png"), x: 0.9, y: 4.15, w: 7.5, h: 0.05 });
  if (process.env.DECK_PRESENTER) s.addText(process.env.DECK_PRESENTER, { x: 0.9, y: 5.9, w: 8, h: 0.4, fontSize: 16, color: WHITE, margin: 0, isTextBox: true });
  s.addText("2026.12  ·  github.com/susie1214/minecraft-rl", { x: 0.9, y: 6.35, w: 8, h: 0.4, fontSize: 13, color: "9FC3F5", margin: 0, isTextBox: true });
}

// 2 contents ------------------------------------------------------------------
pres.addSection({ title: "목차" });
{
  const s = content("목차", "목차", "목표부터 엔더 드래곤까지의 진행 현황");
  const items = [
    ["목표와 환경", "최종 목표, 실제 게임 환경, 도구"],
    ["학습 설계", "학습 흐름, 커리큘럼, 관측·행동·보상, 알고리즘"],
    ["실험", "학습 환경과 조건"],
    ["결과", "상태 트랙, 픽셀 트랙, 성공과 실패 사례"],
    ["정리", "한계, 향후 과제, 엔더 드래곤까지의 진행 현황"],
  ];
  items.forEach(([t, d], i) => {
    const y = 1.85 + i * 0.98;
    card(s, 0.6, y, 12.13, 0.82);
    s.addText(String(i + 1).padStart(2, "0"), { x: 0.85, y, w: 0.9, h: 0.82, fontSize: 26, bold: true, color: BLUE, valign: "middle", margin: 0, isTextBox: true });
    s.addText(t, { x: 1.85, y, w: 3.6, h: 0.82, fontSize: 19, bold: true, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
    s.addText(d, { x: 5.5, y, w: 7.0, h: 0.82, fontSize: 15, color: MUTED, valign: "middle", margin: 0, isTextBox: true });
  });
}

// 3 intro / goal --------------------------------------------------------------
pres.addSection({ title: "01 목표와 환경" });
{
  const s = content("01 목표와 환경", "프로젝트 소개와 최종 목표", "최종 목표는 엔더 드래곤, 이번 발표의 범위는 1~2단계 나무 캐기");
  heading(s, "목표", 0.6, 1.75, 6.2);
  bullets(s, [
    "사람처럼 화면만 보고 키보드·마우스로 조작하는 에이전트",
    "좌표, 블록 정보 같은 게임 내부 정보는 정책 입력에 쓰지 않음",
    "보상과 초기화에만 서버 정보를 쓰고, 그 사실을 명시",
    "구현하지 않은 단계는 완료로 표시하지 않음",
  ], 0.6, 2.25, 6.2, 3.0);
  card(s, 0.6, 5.3, 6.2, 1.4, TINT);
  s.addText([
    { text: "이번 과제  ", options: { bold: true, color: NAVY } },
    { text: "도끼를 든 채 나무 앞 2~4칸에서 시작, 원목 1개를 얻으면 성공 (최대 150스텝 = 30초)" },
  ], { x: 0.85, y: 5.3, w: 5.8, h: 1.4, fontSize: 15, color: INK, valign: "middle", margin: 0, isTextBox: true });
  s.addImage({ path: FIG("pixel_episode_start_hud.png"), x: 7.2, y: 1.8, w: 5.53, h: 3.11 });
  caption(s, "에피소드 시작 화면 (왼쪽 위 글씨는 녹화용 표시, 정책 입력 아님)", 7.2, 5.0, 5.53);
}

// 4 environment & tools -------------------------------------------------------
{
  const s = content("01 목표와 환경", "실제 마인크래프트 환경과 개발 도구", "공식 Java 클라이언트 창을 그대로 캡처하고 Windows 입력으로 조작");
  const rows = [
    [head("구성"), head("사용한 것"), head("역할")],
    ["게임", "Minecraft Java 26.4 클라이언트", "에이전트가 보는 실제 화면"],
    ["서버", "로컬 26.4 서버 (127.0.0.1)", "평지 월드, 평화로움"],
    ["관찰", "mss 화면 캡처 → 84x84", "실측 98.8 fps"],
    ["행동", "Windows SendInput", "키 누름, 상대 마우스 이동, 왼쪽 버튼"],
    ["보상·초기화", "RCON 명령", "인벤토리 개수 확인, 순간이동, 나무 생성"],
    ["학습", "PyTorch 2.11 + CUDA 12.8", "CNN 정책, PPO"],
    ["비교 트랙", "mineflayer 봇 (26.1.2 서버)", "특권 정보 사용 상태 트랙"],
  ];
  s.addTable(rows, { ...TABLE, x: 0.6, y: 1.8, w: 7.2, colW: [1.5, 3.1, 2.6], rowH: 0.5 });
  s.addImage({ path: FIG("stage1_game_view.png"), x: 8.1, y: 1.8, w: 4.63, h: 2.6 });
  caption(s, "1단계 점검: 입력만으로 원목을 캔 직후 화면", 8.1, 4.45, 4.63);
  card(s, 8.1, 4.95, 4.63, 1.75, TINT);
  s.addText("MineRL, MineDojo는 Java 8과 Linux(WSL) 환경이 필요해, Windows에서 바로 실행되는 실제 클라이언트 캡처 방식을 선택", { x: 8.3, y: 4.95, w: 4.25, h: 1.75, fontSize: 13, color: INK, valign: "middle", margin: 0, isTextBox: true });
}

// 5 learning flow -------------------------------------------------------------
pres.addSection({ title: "02 학습 설계" });
{
  const s = content("02 학습 설계", "에이전트의 학습 흐름: 나무 캐기 예시", "한 에피소드 동안 0.2초마다 관찰 → 행동을 반복하고, 512스텝마다 학습");
  const steps = [
    ["게임 시작", "나무 앞 2~4칸으로 순간이동, 방향 ±30° 무작위"],
    ["화면 관찰", "게임 창 캡처, 최근 84x84 4장"],
    ["행동 선택", "CNN 정책이 9개 행동 중 하나를 확률로 선택"],
    ["환경 변화·보상", "원목이 늘면 +1, 매 스텝 -0.001"],
    ["성공 / 시간 종료", "원목 획득 또는 150스텝"],
    ["모델 학습", "512스텝 모이면 PPO로 신경망 갱신"],
    ["새 게임 반복", "나무 위치·방향을 바꿔 다시 시작"],
  ];
  steps.forEach(([t, d], i) => {
    const x = 0.6 + i * 1.75;
    card(s, x, 1.85, 1.6, 3.1, i % 2 ? LIGHT : TINT);
    badge(s, i + 1, x + 0.55, 2.05, i < 5 ? BLUE : NAVY);
    s.addText(t, { x: x + 0.08, y: 2.7, w: 1.44, h: 0.7, fontSize: 15, bold: true, color: NAVY, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.1, y: 3.45, w: 1.4, h: 1.4, fontSize: 12, color: INK, align: "center", valign: "top", margin: 0, isTextBox: true });
  });
  s.addImage({ path: FIG("policy_input_4frames.png"), x: 0.6, y: 5.25, w: 5.6, h: 1.4 });
  caption(s, "정책이 실제로 받는 입력 (84x84 화면 4장)", 0.6, 6.68, 5.6);
  card(s, 6.6, 5.25, 6.13, 1.4, TINT);
  s.addText("가중치는 6단계에서만 바뀜. 그 사이 정책은 고정되고, 모은 경험(화면, 행동, 보상)으로 어드밴티지를 계산해 정책과 가치를 함께 갱신", { x: 6.85, y: 5.25, w: 5.7, h: 1.4, fontSize: 13, color: INK, valign: "middle", margin: 0, isTextBox: true });
}

// 6 curriculum ----------------------------------------------------------------
{
  const s = content("02 학습 설계", "단계별 목표와 커리큘럼", "쉬운 과제부터 학습하고 단계마다 따로 평가");
  const rows = [
    [head("단계"), head("과제"), head("성공 조건"), head("상태")],
    ["1", "실행과 관찰: 캡처, 카메라, 공격, 초기화", "점검 4개 통과", "완료"],
    ["2a", "도끼를 들고 눈앞의 나무 캐기", "원목 1개", pixDone ? "평가 완료" : "학습 중"],
    ["2b", "맨손으로 눈앞의 나무 캐기", "원목 1개", "계획"],
    ["3", "숲에서 나무 찾아가 캐기", "원목 1개", "계획"],
    ["4", "자원 모으기와 제작", "나무·돌 곡괭이", "계획"],
    ["5", "철 도구, 밤 생존", "철 곡괭이로 밤 생존", "계획"],
    ["6~8", "네더 → 엔드 포털 → 드래곤", "엔더 드래곤 처치", "계획"],
  ];
  const colored = rows.map((r, i) => i === 0 ? r : r.map((c, j) => j === 3 ? { text: c, options: { bold: true, color: c === "완료" || c === "평가 완료" ? GREEN : c === "학습 중" ? BLUE : GREY } } : c));
  s.addTable(colored, { ...TABLE, x: 0.6, y: 1.8, w: 8.4, colW: [0.8, 3.9, 2.3, 1.4], rowH: 0.56, fontSize: 14 });
  card(s, 9.3, 1.8, 3.43, 4.5);
  heading(s, "왜 2a를 넣었나", 9.55, 1.95, 3.0);
  bullets(s, [
    "맨손은 원목 하나에 약 3초 = 15스텝 연속 공격",
    "무작위 탐색으로는 성공 확률이 사실상 0: 맨손 상태 학습 63판(약 1만 스텝) 모두 실패",
    "도끼는 약 0.5초(3스텝)로 줄어 보상을 만날 수 있음",
  ], 9.55, 2.5, 3.0, 3.7, 14);
}

// 7 obs / action / reward -----------------------------------------------------
{
  const s = content("02 학습 설계", "관측 정보, 행동 공간, 보상 설계", "정책 입력 · 보상 전용 정보 · 스크립트 동작을 분리");
  const cols = [
    ["관측 (정책 입력)", BLUE, ["게임 창 화면만 사용", "84x84 컬러, 최근 4장 겹침 (움직임 파악)", "좌표, 블록, 인벤토리는 넣지 않음"]],
    ["행동 9개", NAVY, ["가만히, 앞, 뒤 (W/S)", "좌우 회전 15° (마우스 100 px)", "위·아래 보기 7.5°", "점프 (Space)", "공격 (왼쪽 버튼, 연속 선택 시 계속 누름)"]],
    ["보상", ORANGE, ["원목 개수가 늘면 +1, 에피소드 종료", "매 스텝 -0.001 (빨리 캐도록)", "공격·이동 자체에는 보상 없음 (보상 해킹 방지)"]],
  ];
  cols.forEach(([t, c, items], i) => {
    const x = 0.6 + i * 4.13;
    card(s, x, 1.8, 3.87, 3.55);
    s.addText(t, { x: x + 0.3, y: 1.95, w: 3.3, h: 0.5, fontSize: 20, bold: true, color: c, margin: 0, isTextBox: true });
    bullets(s, items, x + 0.3, 2.55, 3.35, 2.7, 14);
  });
  const rows = [
    [head("정보 구분"), head("내용")],
    ["보상 계산에만 사용", "RCON으로 읽은 원목 개수, 카메라 방향(입력 확인용)"],
    ["스크립트 동작 (명시)", "초기화 순간이동, 나무 생성, 도끼 지급, 떨어진 아이템 제거"],
  ];
  s.addTable(rows, { ...TABLE, x: 0.6, y: 5.55, w: 12.13, colW: [2.8, 9.33], rowH: 0.4 });
}

// 8 algorithm -----------------------------------------------------------------
{
  const s = content("02 학습 설계", "적용한 알고리즘과 선택 이유", "작은 CNN + PPO로 처음부터 학습, 다른 방법은 근거와 함께 비교");
  card(s, 0.6, 1.8, 5.6, 4.9, TINT);
  s.addText("PPO + CNN", { x: 0.9, y: 1.95, w: 5, h: 0.6, fontSize: 24, bold: true, color: BLUE, margin: 0, isTextBox: true });
  bullets(s, [
    "Nature-CNN 구조 (합성곱 3층 + 완전연결), 정책과 가치 출력",
    "512스텝 모아 4 epoch, 클리핑 0.2, GAE γ 0.99 λ 0.95",
    "선택 이유: 행동 9개 이산 공간에 적합, 구현이 단순하고 안정적, 강의 핵심 알고리즘",
    "상태 트랙에서 같은 PPO로 파이프라인을 먼저 검증",
  ], 0.9, 2.65, 5.1, 3.9, 15);
  const rows = [
    [head("방법"), head("장점"), head("이 PC에서"), head("판단")],
    ["BC + PPO", "희소 보상 완화", "사용자 시연 필요", "대안 1"],
    ["VPT 미세조정", "긴 과제", "0.5B 모델, 입력 형식 맞춤 필요", "대안 2"],
    ["DreamerV3", "데이터 효율", "A100으로 9일 (논문)", "보류"],
    ["계층형 기술", "4~8단계", "기술별 학습 필요", "나중"],
  ];
  s.addTable(rows, { ...TABLE, x: 6.5, y: 1.8, w: 6.23, colW: [1.55, 1.4, 2.28, 1.0], rowH: 0.62, fontSize: 12 });
  card(s, 6.5, 5.1, 6.23, 1.6);
  s.addText("참고: MineRL Treechop에서 순수 RL(DQN 3.73, A2C 2.61)은 무작위(3.81)와 비슷했고, 시연 학습 BC는 43.9 (arXiv 1907.13440)", { x: 6.75, y: 5.1, w: 5.8, h: 1.6, fontSize: 13, color: INK, valign: "middle", margin: 0, isTextBox: true });
}

// 9 training conditions -------------------------------------------------------
pres.addSection({ title: "03 실험" });
{
  const s = content("03 실험", "학습 환경 및 실험 조건", "실시간 게임 하나로 학습하므로 시간이 가장 큰 제약");
  const rows = [
    [head("항목"), head("값")],
    ["하드웨어", "Ryzen AI 7 350, RTX 5070 Ti Laptop 12 GB, 32 GB RAM"],
    ["행동 주기", "0.2초 (초당 5번 결정)"],
    ["에피소드", "최대 150스텝 (30초)"],
    ["학습량", "100,000스텝 목표, 512스텝마다 업데이트"],
    ["학습 시드 / 평가 시드", "0 / 777 (평가 시작 위치는 학습에 없던 배치)"],
    ["비교 기준", "무작위 정책, 계속 공격만 하는 정책"],
    ["기록", "config.json, log.jsonl, best/latest.pt, 영상(25판마다)"],
  ];
  s.addTable(rows, { ...TABLE, x: 0.6, y: 1.8, w: 7.6, colW: [2.4, 5.2], rowH: 0.56, fontSize: 14 });
  const stats = [["3.9분", "1,024스텝 처리 시간 (시험 학습 실측)"], ["약 6.5시간", "100,000스텝 예상"], ["1개", "동시에 돌릴 수 있는 게임 수"]];
  stats.forEach(([v, l], i) => {
    const y = 1.8 + i * 1.62;
    card(s, 8.6, y, 4.13, 1.45, i === 1 ? TINT : LIGHT);
    s.addText(v, { x: 8.8, y: y + 0.1, w: 3.8, h: 0.75, fontSize: 30, bold: true, color: BLUE, margin: 0, isTextBox: true });
    s.addText(l, { x: 8.8, y: y + 0.85, w: 3.8, h: 0.45, fontSize: 13, color: MUTED, margin: 0, isTextBox: true });
  });
}

// 10 state track results ------------------------------------------------------
pres.addSection({ title: "04 결과" });
{
  const s = content("04 결과", "결과 1: 상태 트랙 (특권 정보 사용, 비교용)", "좌표와 주변 블록을 입력으로 받은 PPO는 15분 만에 목표 블록 도달·채굴 100%");
  s.addImage({ path: FIG("state_ppo_curve.png"), x: 0.6, y: 1.75, w: 7.4, h: 2.87 });
  s.addImage({ path: FIG("state_eval.png"), x: 0.6, y: 4.65, w: 5.63, h: 2.25 });
  card(s, 8.4, 1.8, 4.33, 4.9, LIGHT);
  tag(s, "특권 정보", 8.65, 1.95, ORANGE, 1.3);
  bullets(s, [
    "봇 8개 병렬, 22,528스텝, 15분",
    "평가 40판: PPO 40/40 (평균 15.6스텝), 규칙 기반 40/40 (16.7), 무작위 2/40",
    "사람이 화면에서 볼 수 없는 정보를 쓰므로 최종 목표와 별개인 상한선 참고값",
    "학습 코드와 PPO 구현이 정상임을 확인하는 용도",
  ], 8.65, 2.45, 3.85, 4.1, 14);
}

// 11 pixel results ------------------------------------------------------------
{
  const s = content("04 결과", "결과 2: 픽셀 트랙 나무 캐기", pixDone ? "실제 화면만 보고 학습한 PPO와 비교 기준의 평가" : "학습 진행 중: 결과는 학습이 끝나면 이 슬라이드에 채워짐");
  if (pixEps.length) {
    const win = 50, xs = [], ys = [];
    for (let i = 0; i < pixEps.length; i++) {
      const a = pixEps.slice(Math.max(0, i - win + 1), i + 1);
      if (i % Math.max(1, Math.floor(pixEps.length / 40)) === 0 || i === pixEps.length - 1) {
        xs.push(String(Math.round(pixEps[i].step / 1000)));
        ys.push(Math.round((100 * a.filter((r) => r.success).length) / a.length));
      }
    }
    s.addChart(pres.charts.LINE, [{ name: "성공률 %", labels: xs, values: ys }], {
      x: 0.6, y: 1.7, w: 7.4, h: 5.1, chartColors: [BLUE], lineSize: 2, lineDataSymbol: "none",
      valAxisMinVal: 0, valAxisMaxVal: 100, valAxisLabelFontSize: 12, catAxisLabelFontSize: 11,
      valAxisLabelColor: MUTED, catAxisLabelColor: MUTED, valAxisLabelFontFace: FONT, catAxisLabelFontFace: FONT,
      valGridLine: { color: "E5E7EB", size: 0.75 }, catGridLine: { style: "none" }, showLegend: false,
      showTitle: true, title: "학습 중 성공률 % (최근 50판)", titleFontSize: 13, titleColor: INK, titleFontFace: FONT,
      showCatAxisTitle: true, catAxisTitle: "환경 스텝 (천)", catAxisTitleFontSize: 12, catAxisTitleColor: MUTED, catAxisTitleFontFace: FONT,
    });
  } else {
    card(s, 0.6, 1.8, 7.4, 4.9);
    s.addText("학습 기록 없음 (미완료)", { x: 0.6, y: 1.8, w: 7.4, h: 4.9, fontSize: 20, color: GREY, align: "center", valign: "middle", margin: 0, isTextBox: true });
  }
  card(s, 8.4, 1.8, 4.33, 4.9, TINT);
  heading(s, "평가 (시드 777)", 8.65, 1.95, 3.9);
  if (pixEval) {
    const label = { ppo: "PPO", random: "무작위", always_attack: "계속 공격" };
    const rows = [[head("정책"), head("성공"), head("평균 스텝")]].concat(Object.entries(pixEval).map(([k, v]) =>
      [label[k] || k, `${v.success} / ${v.episodes}`, v.mean_steps_success == null ? "-" : v.mean_steps_success.toFixed(1)]));
    s.addTable(rows, { ...TABLE, x: 8.65, y: 2.5, w: 3.85, colW: [1.35, 1.2, 1.3], rowH: 0.5, fontSize: 13 });
    const last = pixUpd.length ? pixUpd[pixUpd.length - 1] : null;
    if (last) caption(s, `학습 ${last.update_at_step.toLocaleString()}스텝, ${Math.round(last.minutes)}분`, 8.65, 4.7, 3.85);
  } else {
    s.addText("평가 미실시", { x: 8.65, y: 2.6, w: 3.85, h: 0.6, fontSize: 18, bold: true, color: GREY, margin: 0, isTextBox: true });
    caption(s, "PPO, 무작위, 계속 공격 각 30판 예정", 8.65, 3.2, 3.85);
  }
}

// 12 demo video ---------------------------------------------------------------
{
  const s = content("04 결과", "플레이 영상", pixVideo ? "학습된 정책이 실제 게임 화면에서 행동하는 모습" : "학습 초기 무작위에 가까운 행동 (학습 전 비교용)");
  if (pixVideo) {
    s.addMedia({ type: "video", path: pixVideo, cover: "data:image/png;base64," + fs.readFileSync(FIG("pixel_episode_start_hud.png")).toString("base64"), x: 0.6, y: 1.8, w: 7.6, h: 4.28 });
  } else {
    s.addImage({ path: FIG("pixel_random_mid.png"), x: 0.6, y: 1.8, w: 7.6, h: 4.28 });
  }
  caption(s, pixVideo ? "슬라이드에서 재생" : "시험 학습 3번째 판 중간 장면 (학습 전)", 0.6, 6.15, 7.6);
  card(s, 8.6, 1.8, 4.13, 4.9);
  heading(s, "보는 포인트", 8.85, 1.95, 3.6);
  bullets(s, [
    "조준점(가운데 +)이 나무에 맞춰지는지",
    "공격을 끊지 않고 이어 누르는지",
    "나무가 화면 밖이면 회전해서 찾는지",
    "왼쪽 위 표시: 목표, 행동, 누적 보상 (녹화용)",
  ], 8.85, 2.5, 3.65, 4.0, 14);
}

// 13 success / failure ----------------------------------------------------------
{
  const s = content("04 결과", "성공 사례, 실패 사례와 원인", "실제로 겪은 문제를 기록하고 원인을 확인한 뒤 고침");
  const cases = [
    ["실패", ORANGE, "첫 캡처가 검은 화면", "VS Code 창이 게임을 가림. 화면 복사 방식이라 게임이 맨 앞이어야 함 → 포커스 대기, 단색 화면 검사 추가"],
    ["실패", ORANGE, "마우스 입력이 무시됨", "설정 메뉴가 열려 있었음 (캡처로 확인) → 회전이 실제로 되는지 RCON으로 확인 후 시작"],
    ["실패", ORANGE, "맨손 학습 63판 모두 0회 성공", "원목 하나에 15스텝 연속 공격 필요, 희소 보상 → 2a단계 도끼 지급"],
    ["실패", ORANGE, "도끼가 손에 없었음", "핫바 1번 칸에 넣었지만 선택된 칸은 8번 (학습 영상으로 발견) → 든 칸에 지급하고 매 초기화마다 확인"],
    ["성공", GREEN, "입력만으로 카메라·채굴 제어", "마우스 300 px = 45°, 4초 공격으로 원목 1개, 캡처 98.8 fps"],
    ["성공", GREEN, "상태 트랙 PPO", "특권 정보 입력으로 40/40, 파이프라인 검증"],
  ];
  cases.forEach(([t, c, h, d], i) => {
    const y = 1.75 + i * 0.86;
    card(s, 0.6, y, 12.13, 0.76, t === "성공" ? "E8F5EF" : "FDEEE6");
    tag(s, t, 0.85, y + 0.22, c, 0.9);
    s.addText(h, { x: 1.95, y, w: 3.6, h: 0.76, fontSize: 15, bold: true, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
    s.addText(d, { x: 5.6, y, w: 6.95, h: 0.76, fontSize: 13, color: INK, valign: "middle", margin: 0, isTextBox: true });
  });
}

// 14 limits & future --------------------------------------------------------------
pres.addSection({ title: "05 정리" });
{
  const s = content("05 정리", "한계와 향후 개선 방향", "확인된 한계와 아직 하지 않은 계획을 구분");
  heading(s, "한계 (확인됨)", 0.6, 1.75, 5.9);
  bullets(s, [
    "실시간 게임 하나뿐: 초당 5스텝, 학습 중 PC 사용 불가",
    "도끼 지급, 가까운 나무 등 쉬운 시작 조건 (2a단계)",
    "시드 하나로 학습, 평가는 30판",
    "학습 중 창 포커스를 잃으면 게임이 일시정지 메뉴를 열어 대기 발생",
  ], 0.6, 2.25, 5.9, 4.4);
  heading(s, "향후 과제", 6.83, 1.75, 5.9);
  const plans = ["맨손(2b)과 숲 탐색(3단계)으로 확장", "사용자 플레이 30~60분 녹화 → 행동 복제(BC) 후 PPO", "VPT 사전학습 모델 미세조정 검토", "여러 시드와 다른 나무 종류(자작나무)로 일반화 평가"];
  plans.forEach((p, i) => {
    const y = 2.25 + i * 1.08;
    card(s, 6.83, y, 5.9, 0.9);
    tag(s, "계획", 7.03, y + 0.29, GREY);
    s.addText(p, { x: 8.3, y, w: 4.3, h: 0.9, fontSize: 14, color: INK, valign: "middle", margin: 0, isTextBox: true });
  });
}

// 15 dragon progress ----------------------------------------------------------------
{
  const s = content("05 정리", "엔더 드래곤 처치까지의 진행 현황", "8단계 중 1단계 완료, 2단계 진행, 3~8단계는 계획 (미달성)");
  const stages = ["실행·관찰", "눈앞 나무", "나무 찾기", "제작", "철·생존", "네더", "엔드 포털", "드래곤"];
  stages.forEach((t, i) => {
    const x = 0.6 + i * 1.52;
    const st = i === 0 ? "완료" : i === 1 ? (pixDone ? "2a 평가" : "진행 중") : "미달성";
    const col = i === 0 ? GREEN : i === 1 ? BLUE : GREY;
    card(s, x, 2.0, 1.4, 2.2, i < 2 ? TINT : LIGHT);
    badge(s, i + 1, x + 0.45, 2.15, col);
    s.addText(t, { x: x + 0.05, y: 2.8, w: 1.3, h: 0.6, fontSize: 14, bold: true, color: NAVY, align: "center", valign: "middle", margin: 0, isTextBox: true });
    s.addText(st, { x: x + 0.05, y: 3.45, w: 1.3, h: 0.5, fontSize: 13, bold: true, color: col, align: "center", valign: "middle", margin: 0, isTextBox: true });
  });
  card(s, 0.6, 4.6, 12.13, 2.1);
  heading(s, "현실적인 거리", 0.9, 4.75, 5);
  bullets(s, [
    "순수 강화학습으로 드래곤을 잡은 공개 사례는 찾지 못함 (2026-12-11 검색 기준)",
    "OpenAI VPT도 GPU 80개 · CPU 56,719개 규모의 RL 미세조정 후 다이아몬드 곡괭이 성공률 2.5% (arXiv 2206.11795)",
    "이 프로젝트의 다음 현실적 목표: 맨손 나무 캐기와 숲에서 나무 찾기",
  ], 0.9, 5.2, 11.6, 1.45, 14);
}

// 16 closing --------------------------------------------------------------------
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "05 정리" });
  s.addText("정리", { x: 0.9, y: 1.3, w: 11, h: 0.6, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText([
    { text: "실제 게임 화면 + 키보드·마우스만으로 제어하는 학습 환경을 Windows에서 구축하고 검증", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "희소 보상 문제를 확인하고 커리큘럼(도끼 지급)으로 학습 가능한 첫 단계를 설계", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "엔더 드래곤까지는 8단계 중 1단계 완료, 나머지는 계획", options: { bullet: { indent: 18 } } },
  ], { x: 0.9, y: 2.1, w: 11.5, h: 2.6, fontSize: 20, color: WHITE, margin: 0, paraSpaceAfter: 12, isTextBox: true });
  s.addImage({ path: ASSET("divider.png"), x: 0.9, y: 4.9, w: 7.5, h: 0.05 });
  s.addText("코드, 설정, 평가 기록: github.com/susie1214/minecraft-rl", { x: 0.9, y: 5.2, w: 11, h: 0.5, fontSize: 16, color: "DCE6F7", margin: 0, isTextBox: true });
  s.addText("감사합니다", { x: 0.9, y: 5.9, w: 11, h: 0.8, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
}

pres.writeFile({ fileName: process.env.DECK_OUT || path.join(__dirname, "minecraft_rl_presentation.pptx") }).then((f) => console.log("wrote", f));
