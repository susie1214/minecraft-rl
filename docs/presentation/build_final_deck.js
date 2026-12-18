// Builds minecraft_rl_final.pptx: reinforcement learning agent toward the Ender Dragon (RL experiments + Nether progress).
// Numbers come from runs/progress/log.jsonl and the server log, copied here by hand (runs/ is not committed).
// Run: node build_dragon_deck.js   (optional env: DECK_PRESENTER, DECK_OUT)
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.join(__dirname, "..", "..");
const MS = (f) => path.join(ROOT, "results", "milestones", f);

const NAVY = "1E2761", BLUE = "257DE0", ORANGE = "F47230", GREEN = "00A37A", RED = "D64545", GREY = "8A93A6";
const INK = "1F2430", MUTED = "5B6170", LIGHT = "F3F5F9", TINT = "E8F0FC", LINE = "D9DEE7", WHITE = "FFFFFF";
const FONT = "Malgun Gothic";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = "마인크래프트 강화학습 에이전트";
pres.author = "susie1214";

pres.defineSlideMaster({ title: "COVER", background: { color: NAVY }, objects: [] });
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { text: { text: "강화학습 개인 프로젝트 · 마인크래프트 강화학습 에이전트", options: { x: 0.6, y: 7.02, w: 6, h: 0.3, fontSize: 10, color: MUTED, fontFace: FONT, margin: 0 } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.13, h: 0.62, fontSize: 28, bold: true, color: NAVY, fontFace: FONT, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.97, w: 12.13, h: 0.4, fontSize: 15, color: BLUE, fontFace: FONT, margin: 0, valign: "middle" }, text: "" } },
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
    { x, y, w, h, fontSize: size, color: INK, margin: 0, valign: "top", paraSpaceAfter: 8, isTextBox: true });
}
function badge(s, n, x, y, color = BLUE) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.5, h: 0.5, fill: { color }, line: { color } });
  s.addText(String(n), { x, y, w: 0.5, h: 0.5, fontSize: 15, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
function caption(s, text, x, y, w) {
  s.addText(text, { x, y, w, h: 0.32, fontSize: 11, color: MUTED, margin: 0, isTextBox: true });
}
function shot(s, file, x, y, w, cap) {
  const h = w * 480 / 854;
  s.addImage({ path: MS(file), x, y, w, h, rounding: false });
  if (cap) caption(s, cap, x, y + h + 0.06, w);
  return h;
}
const head = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY } } });
const TABLE = { fontSize: 13, fontFace: FONT, color: INK, border: { type: "solid", pt: 0.75, color: LINE }, margin: 0.06 };
const table = (s, rows, opt) => s.addTable(rows.map((r, i) => i === 0 ? r.map(head) : r), { ...TABLE, ...opt });
const CHART_TEXT = { catAxisLabelColor: MUTED, valAxisLabelColor: MUTED, catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT,
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, dataLabelFontFace: FONT, dataLabelFontSize: 12, dataLabelColor: INK,
  titleFontFace: FONT, titleFontSize: 14, titleColor: NAVY, catGridLine: { style: "none" }, showLegend: false };
const FIG = (f) => path.join(ROOT, "results", "figures", f);
function pic(s, file, x, y, w, ratio, cap) {
  const h = w * ratio;
  s.addImage({ path: file, x, y, w, h });
  if (cap) caption(s, cap, x, y + h + 0.06, w);
  return h;
}

// 1 cover ---------------------------------------------------------------------
pres.addSection({ title: "표지" });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "표지" });
  s.addText("강화학습 개인 프로젝트 · 최종 보고", { x: 0.9, y: 1.5, w: 11, h: 0.5, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText("마인크래프트 강화학습 에이전트", { x: 0.9, y: 2.05, w: 11.8, h: 1.0, fontSize: 42, bold: true, color: WHITE, margin: 0, isTextBox: true });
  s.addText("화면을 보고 키보드·마우스로 움직이는 에이전트: PPO로 기술을 배우고, 엔더 드래곤을 향해 네더 요새까지", { x: 0.9, y: 3.15, w: 11.5, h: 0.9, fontSize: 19, color: "DCE6F7", margin: 0, isTextBox: true });
  shot(s, "progress_r10_blaze.png", 8.6, 4.35, 3.9);
  if (process.env.DECK_PRESENTER) s.addText(process.env.DECK_PRESENTER, { x: 0.9, y: 5.9, w: 7, h: 0.4, fontSize: 16, color: WHITE, margin: 0, isTextBox: true });
  s.addText("2026.12  ·  github.com/susie1214/minecraft-rl", { x: 0.9, y: 6.35, w: 7, h: 0.4, fontSize: 13, color: "9FC3F5", margin: 0, isTextBox: true });
}

// 2 summary -------------------------------------------------------------------
pres.addSection({ title: "요약" });
{
  const s = content("요약", "한눈에 보기", "강화학습(PPO)으로 기술을 배우는 에이전트를 실제 게임에서 돌림. 드래곤은 아직");
  const stats = [
    ["0 → 100%", "PPO 학습 성공률", "화면 픽셀만 보고 나무 캐기: 평가 30판 중 30판 성공 (무작위 행동 0판)"],
    ["8 / 11", "단계 도달", "나무 → 돌 → 철 → 다이아 → 포털 → 네더 → 금 부츠 → 네더 요새"],
    ["4 / 7", "블레이즈 막대", "요새의 블레이즈를 잡아 확보. 엔더의 눈 재료"],
  ];
  stats.forEach(([n, l, d], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.75, 3.9, 2.55, TINT);
    s.addText(n, { x: x + 0.3, y: 1.9, w: 3.4, h: 1.0, fontSize: 40, bold: true, color: NAVY, margin: 0, isTextBox: true });
    s.addText(l, { x: x + 0.3, y: 2.9, w: 3.4, h: 0.4, fontSize: 17, bold: true, color: BLUE, margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.3, y: 3.35, w: 3.4, h: 0.85, fontSize: 13, color: MUTED, margin: 0, valign: "top", isTextBox: true });
  });
  card(s, 0.6, 4.6, 12.13, 2.15);
  heading(s, "핵심 메시지", 0.9, 4.72, 6);
  bullets(s, [
    "에이전트는 강화학습의 기본 고리(보고 → 행동 → 보상)로 움직이고, 짧은 기술은 PPO로 직접 학습했다",
    "드래곤처럼 몇 시간짜리 목표는 보상이 너무 늦게 와서 순수 강화학습으로는 어렵다 → 학습한 기술 + 계획 + 스크립트 기술로 나눔",
    "실패할 때마다 원인을 찾아 고치고 다시 실행 (네더 구간만 실행 48회). 서버 정보를 쓴 곳과 사람이 개입한 곳은 모두 표시",
  ], 0.9, 5.15, 11.6, 1.55, 14);
}

// 3 RL basics -------------------------------------------------------------------
pres.addSection({ title: "01 강화학습 에이전트" });
{
  const s = content("01 강화학습 에이전트", "강화학습이란: 해 보고, 보상을 받고, 더 나은 행동을 배운다", "사람이 정답을 알려 주지 않아도 점수(보상)만으로 배우는 방법");
  const boxes = [["에이전트", "신경망 정책\n(무엇을 누를지 결정)", 0.8, BLUE], ["환경", "실제 마인크래프트\n게임 창", 8.73, GREEN]];
  boxes.forEach(([t, d, x, c]) => {
    card(s, x, 1.8, 3.8, 1.9, TINT);
    s.addText(t, { x, y: 1.9, w: 3.8, h: 0.6, fontSize: 22, bold: true, color: c, align: "center", margin: 0, isTextBox: true });
    s.addText(d, { x, y: 2.5, w: 3.8, h: 1.0, fontSize: 14, color: INK, align: "center", margin: 0, isTextBox: true });
  });
  s.addShape(pres.shapes.RIGHT_ARROW, { x: 4.75, y: 1.95, w: 3.85, h: 0.5, fill: { color: ORANGE }, line: { color: ORANGE } });
  s.addText("행동: 키보드·마우스 (앞으로, 회전, 공격 …)", { x: 4.75, y: 1.5, w: 3.85, h: 0.4, fontSize: 12, color: INK, align: "center", margin: 0, isTextBox: true });
  s.addShape(pres.shapes.LEFT_ARROW, { x: 4.75, y: 3.0, w: 3.85, h: 0.5, fill: { color: GREY }, line: { color: GREY } });
  s.addText("관찰: 화면 4장 + 보상: 점수", { x: 4.75, y: 3.5, w: 3.85, h: 0.4, fontSize: 12, color: INK, align: "center", margin: 0, isTextBox: true });
  table(s, [
    ["용어", "쉬운 뜻", "나무 캐기 실험에서"],
    ["상태·관찰", "에이전트가 보는 것", "게임 화면 84×84 픽셀 4장 (움직임을 보려고 연속 4장)"],
    ["행동", "에이전트가 하는 것", "가만히, 앞, 뒤, 왼쪽 회전, 오른쪽 회전, 공격 (6개)"],
    ["보상", "잘했는지 알려 주는 점수", "원목을 얻으면 +1, 한 걸음마다 −0.001 (빨리 끝내라는 뜻)"],
    ["정책", "상황 → 행동 규칙", "신경망. 학습 전에는 무작위, 학습 후에는 나무로 가서 캠"],
  ], { x: 0.6, y: 4.2, w: 12.13, colW: [1.9, 3.2, 7.03], fontSize: 13 });
}

// 4 algorithms ------------------------------------------------------------------
{
  const s = content("01 강화학습 에이전트", "알고리즘 한눈에: 무엇을 썼고, 무엇을 안 썼나", "수업에서 배운 알고리즘과 이 프로젝트의 관계. 사용 여부는 코드 기준");
  table(s, [
    ["알고리즘", "쉬운 설명", "이 프로젝트"],
    ["Q-learning", "상태마다 \"이 행동은 몇 점짜리\" 표를 채워 가며 배움", "사용 안 함. 화면 픽셀은 상태가 너무 많아 표로 못 만듦 (비교 기준)"],
    ["DQN", "Q 표 대신 신경망. 게임 화면을 보고 점수를 예측", "알고리즘은 사용 안 함. DQN 논문의 화면 인코더(CNN, 4프레임 84×84)를 가져와 PPO에 씀"],
    ["PPO", "행동 확률(정책)을 직접 고침. 한 번에 너무 많이 바뀌지 않게 자름(clip)", "사용. 상태 PPO(건초 캐기), 픽셀 PPO(나무 캐기), 보상 설계 실험"],
    ["Actor-Critic, GAE", "배우(정책)와 평론가(가치)를 함께 학습, 보상을 시간에 맞게 나눔", "사용. PPO 안에 포함 (γ 0.99, λ 0.95)"],
    ["모방학습 (BC)", "선생 행동을 그대로 따라 하기 (지도학습)", "사용. 스크립트 선생을 보고 소 잡기"],
    ["DAgger", "학생이 직접 해 본 장면에 선생이 정답을 달아 줌", "사용. 소 잡기 4라운드"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [2.2, 4.6, 5.33], fontSize: 12.5 });
  card(s, 0.6, 5.85, 12.13, 0.9, TINT);
  s.addText("PPO를 고른 이유: 행동이 몇 개뿐인 이산 행동이고, 봇 여러 개를 동시에 돌려도 학습이 안정적이며, VPT·Plan4MC 등 마인크래프트 연구에서 기본으로 쓰임",
    { x: 0.9, y: 5.85, w: 11.6, h: 0.9, fontSize: 14, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
}

// 5 PPO explained ------------------------------------------------------------------
{
  const s = content("01 강화학습 에이전트", "PPO 쉽게 보기", "Proximal Policy Optimization (Schulman 외, 2017)");
  const steps = [["모으기", "지금 정책으로 512걸음 게임을 해 보고 화면·행동·보상을 저장", BLUE],
    ["평가하기", "평론가(가치망)가 \"예상보다 좋았나\"를 계산 = 이득(advantage)", ORANGE],
    ["고치기", "좋았던 행동은 확률을 올리고 나빴던 행동은 내림. 단, 변화는 ±20%로 자름", GREEN]];
  steps.forEach(([t, d, c], i) => {
    const x = 0.8 + i * 4.15;
    card(s, x, 1.7, 3.5, 2.1, TINT);
    badge(s, i + 1, x + 0.25, 1.9, c);
    s.addText(t, { x: x + 0.9, y: 1.85, w: 2.5, h: 0.55, fontSize: 19, bold: true, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.3, y: 2.5, w: 3.0, h: 1.2, fontSize: 13, color: INK, margin: 0, valign: "top", isTextBox: true });
    if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 3.6, y: 2.5, w: 0.45, h: 0.45, fill: { color: GREY }, line: { color: GREY } });
  });
  table(s, [
    ["설정", "값", "뜻"],
    ["한 번에 모으는 걸음", "512", "이만큼 해 보고 한 번 고침"],
    ["반복 학습", "4번 × 미니배치 128", "같은 데이터를 4번 나눠서 봄"],
    ["학습률", "0.00025", "한 번에 고치는 크기"],
    ["할인율 γ / GAE λ", "0.99 / 0.95", "먼 미래 보상을 얼마나 믿을지"],
    ["엔트로피 계수", "0.01", "너무 빨리 한 행동만 고집하지 않게 탐험 유도"],
  ], { x: 0.8, y: 4.1, w: 11.75, colW: [3.2, 3.0, 5.55], fontSize: 13 });
}

// 6 state PPO ------------------------------------------------------------------
pres.addSection({ title: "02 강화학습 실험" });
{
  const s = content("02 강화학습 실험", "실험 1: 상태 PPO, 봇 8마리가 건초 기둥까지 가서 캐기", "입력은 좌표·방향 숫자(서버 정보, 표시). 빠르게 학습 구조를 검증하는 단계");
  s.addChart(pres.charts.LINE, [{ name: "성공률", labels: ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "14", "18", "22"], values: [0, 11, 20, 33, 47, 63, 74, 79, 95, 100, 100, 100, 100] }], {
    x: 0.6, y: 1.6, w: 7.2, h: 4.6, chartColors: [BLUE], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "성공률 (%) · 가로축: 학습 걸음 (천)", ...CHART_TEXT });
  caption(s, "runs_ppo_reach.out, 업데이트(1,024걸음)마다 최근 에피소드 성공률", 0.6, 6.3, 7.2);
  card(s, 8.1, 1.6, 4.63, 5.15);
  heading(s, "결과", 8.4, 1.75, 4);
  bullets(s, [
    "약 1.1만 걸음(6.5분) 만에 성공률 0% → 100%",
    "성공까지 걸음 200 → 약 18걸음으로 줄어듦 (12분)",
    "보상: 건초를 캐면 +10, 가까워진 만큼 +, 걸음마다 −0.01",
    "정책망: 256칸 2층 신경망 (Actor-Critic)",
    "의미: PPO 구현과 게임 연결이 제대로 동작함을 확인",
  ], 8.4, 2.25, 4.1, 4.4, 14);
}

// 7 pixel PPO ------------------------------------------------------------------
{
  const s = content("02 강화학습 실험", "실험 2: 픽셀 PPO, 화면만 보고 나무 캐기", "실제 게임 창을 캡처해 신경망에 넣고, 키보드·마우스로 조작. 10만 걸음, 약 7.7시간");
  pic(s, FIG("policy_input_4frames.png"), 0.6, 1.6, 6.0, 252 / 1008, "정책이 보는 입력: 84×84 화면 4장 (DQN식 CNN 인코더)");
  s.addChart(pres.charts.LINE, [{ name: "성공률", labels: ["10", "20", "31", "41", "51", "61", "72", "82", "92", "100"], values: [16, 78, 90, 92, 92, 96, 100, 100, 100, 96] }], {
    x: 0.6, y: 3.35, w: 6.0, h: 3.3, chartColors: [ORANGE], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 6,
    valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "최근 50판 성공률 (%) · 가로축: 걸음 (천)", ...CHART_TEXT });
  s.addChart(pres.charts.BAR, [{ name: "평가 30판 성공", labels: ["무작위 행동", "계속 공격만", "PPO 정책"], values: [0, 3, 30] }], {
    x: 6.93, y: 1.6, w: 5.8, h: 3.4, barDir: "col", chartColors: [GREEN], showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: 32, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "같은 시드 30판 평가: 성공 횟수", ...CHART_TEXT });
  card(s, 6.93, 5.2, 5.8, 1.55, TINT);
  bullets(s, [
    "PPO 30/30 성공, 성공까지 평균 9.3걸음",
    "비교 기준: 무작위 0/30, 공격만 3/30",
  ], 7.2, 5.35, 5.3, 1.3, 14);
}

// 8 reward shaping ------------------------------------------------------------------
{
  const s = content("02 강화학습 실험", "실험 3: 보상 설계 (reward shaping)", "\"나무를 보고 있으면 조금 더 점수\"를 주면 빨리 배우나? 정책은 못 보는 서버 정보로 보상만 계산");
  table(s, [
    ["", "기본 보상", "보상 설계 추가 (계수 0.2)"],
    ["보상", "원목 +1, 걸음 −0.001", "+ 나무 쪽을 볼수록 점수 (잠재 함수 방식, 최적 정책은 그대로 유지)"],
    ["2만 걸음 시점 성공률", "78%", "92%"],
    ["학습 시간 (10만 걸음)", "460분", "160분"],
    ["최종 평가 (30판)", "30/30, 평균 9.3걸음", "30/30, 평균 15.3걸음"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [3.2, 3.6, 5.33], fontSize: 13.5 });
  card(s, 0.6, 4.4, 12.13, 2.35);
  heading(s, "배운 점", 0.9, 4.5, 6);
  bullets(s, [
    "보상 설계는 초반 학습을 빠르게 했다 (2만 걸음에서 78% → 92%)",
    "하지만 최종 정책은 오히려 느렸다 (9.3 → 15.3걸음): \"쳐다보기\" 점수에 맞춰진 습관이 남음",
    "그래서 보상 설계 계수를 3만 걸음 동안 0으로 줄이는 실험(anneal)도 진행",
  ], 0.9, 4.95, 11.6, 1.7, 14);
}

// 9 imitation ------------------------------------------------------------------
{
  const s = content("02 강화학습 실험", "실험 4: 소 잡기, 모방학습 + DAgger", "움직이는 목표는 훨씬 어려웠다: 학생 정책이 선생보다 크게 낮음");
  s.addChart(pres.charts.BAR, [{ name: "성공률(%)", labels: ["선생 (스크립트)", "DAgger 0회", "DAgger 1회", "DAgger 2회", "DAgger 3회", "최종 학생"],
    values: [65, 43.3, 33.3, 6.7, 0, 10] }], {
    x: 0.6, y: 1.6, w: 7.4, h: 4.9, barDir: "col", chartColors: [BLUE], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0",
    valAxisMaxVal: 80, valAxisMinVal: 0, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "철 장비로 소 처치 성공률 (%)", ...CHART_TEXT });
  caption(s, "선생 39/60, DAgger 각 30판(13, 10, 2, 0), 최종 학생 3/30", 0.6, 6.55, 7.4);
  card(s, 8.3, 1.6, 4.43, 5.15);
  heading(s, "배운 점", 8.6, 1.75, 4);
  bullets(s, [
    "나무는 가만히 있지만 소는 움직여서 적은 데이터로 일반화가 안 됨",
    "DAgger를 반복할수록 오히려 나빠짐",
    "결론: 짧고 고정된 과제는 PPO로 충분, 길고 변하는 과제는 쪼개야 함",
    "→ 드래곤까지는 계층 구조로 전환",
  ], 8.6, 2.25, 3.95, 4.4, 14);
}

// 10 why hierarchy ------------------------------------------------------------------
pres.addSection({ title: "03 드래곤까지의 설계" });
{
  const s = content("03 드래곤까지의 설계", "왜 드래곤은 PPO 하나로 안 되나", "보상이 몇 시간 뒤에 한 번 온다 (희소 보상) → 기술을 쪼개서 조합");
  table(s, [
    ["사례 (웹 검색 2026-12-12)", "드래곤", "방식"],
    ["VPT (OpenAI 2022)", "아니오", "영상 7만 시간 모방 + PPO, 다이아 곡괭이 2.5%"],
    ["DreamerV3 (Nature 2025)", "아니오", "세계 모델 강화학습, 다이아몬드까지"],
    ["Plan4MC (2023)", "아니오", "기술을 PPO로 학습, 기술 그래프 위에서 계획"],
    ["AltoClef (2021)", "예 (프로젝트 주장)", "작업을 작은 과제로 쪼갠 스크립트 봇"],
    ["Gemini Argon 에이전트 (arXiv 2610.22319)", "예 (27시간, 사망 605회)", "코딩 에이전트가 봇 코드를 작성"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [4.3, 2.4, 5.43], fontSize: 13 });
  table(s, [
    ["층", "역할", "방법"],
    ["계획기", "다음 기술 고르기 (나무 → 돌 → … → 드래곤)", "아이템 의존 그래프, 단계별 라운드"],
    ["학습 기술", "짧은 기술 (나무 캐기, 몹 처치)", "PPO, 모방학습, DAgger"],
    ["스크립트 기술", "이동, 굴 파기, 제작, 포털, 전투", "목표를 계산해 키보드·마우스로 실행"],
  ], { x: 0.6, y: 4.45, w: 12.13, colW: [2.2, 5.0, 4.93], fontSize: 13 });
}

// 11 loop & progress table ------------------------------------------------------------------
{
  const s = content("03 드래곤까지의 설계", "진행 방식: 강해지기 → 확인 전투 → 다음 단계", "단계마다 장비를 만들고 몹으로 확인. 실패하면 원인을 고쳐 다시 실행");
  table(s, [
    ["단계", "결과", "공격력", "방어력"],
    ["1~2 나무·돌", "나무·돌 도구, 화로 (각 1분 안팎)", "4 → 5", "0"],
    ["3 철", "철 29개 제련, 철 장비 전체 (35분)", "6", "15"],
    ["4 다이아몬드", "21개 채굴 (9.6분), 곡괭이·검·흉갑·레깅스", "7", "18"],
    ["5~7 포털·네더", "흑요석 → 포털 건설·점화 → 네더 진입", "-", "-"],
    ["8 네더 준비", "금 부츠(피글린 회피), 철 갑옷 재제작, 방패", "-", "14"],
    ["9 네더 요새", "요새 도착, 블레이즈 처치 → 막대 4개 (목표 7)", "5", "0 (불에 다 닳음)"],
    ["10~11 엔드·드래곤", "엔더 진주, 엔더의 눈, 엔드 포털, 드래곤", "-", "-"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [2.4, 6.3, 1.4, 2.03], fontSize: 13 });
  caption(s, "공격력·방어력: 게임 속성값을 서버에서 읽음 (표시). 수치는 마지막 성공 실행 기준", 0.6, 6.45, 12);
}

// 12 scenes ------------------------------------------------------------------
pres.addSection({ title: "04 결과" });
{
  const s = content("04 결과", "단계별 장면", "에이전트가 직접 진행한 게임 화면 캡처");
  const w = 3.85;
  shot(s, "progress_r3_iron_inventory.png", 0.6, 1.55, w, "철: 철 갑옷 전체");
  shot(s, "progress_r4_diamond_inventory.png", 4.74, 1.55, w, "다이아몬드 장비");
  shot(s, "progress_r6_portal.png", 8.88, 1.55, w, "직접 쌓아 점화한 포털");
  shot(s, "progress_r9_gold_boots.png", 0.6, 4.25, w, "금 부츠 (피글린 회피)");
  shot(s, "progress_r10_fortress.png", 4.74, 4.25, w, "네더 요새 도착");
  shot(s, "progress_r10_blaze.png", 8.88, 4.25, w, "블레이즈 처치");
}

// 13 checkpoint fights ----------------------------------------------------------
{
  const s = content("04 결과", "확인 전투: 다이아 장비로 6종 중 5종 처치", "처치 판정은 게임 처치 통계");
  s.addChart(pres.charts.BAR, [{ name: "처치 시간(초)", labels: ["거미", "좀비", "마녀", "엔더맨", "스켈레톤"], values: [2.0, 2.2, 3.5, 5.5, 19.4] }], {
    x: 0.6, y: 1.6, w: 6.2, h: 4.3, barDir: "bar", chartColors: [GREEN], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
    valAxisMinVal: 0, valAxisMaxVal: 22, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "다이아 장비 처치 시간 (초)", ...CHART_TEXT });
  caption(s, "크리퍼: 60초 안에 처치 못 함 (실패도 그대로 기록)", 0.6, 6.0, 6.2);
  shot(s, "checkpoint_enderman_fight.png", 7.3, 1.6, 5.2, "엔더맨 (체력 38) 5.5초");
  shot(s, "checkpoint_witch_fight.png", 7.3, 5.0, 2.5, "마녀 3.5초");
  shot(s, "checkpoint_zombie_fight.png", 10.0, 5.0, 2.5, "좀비 2.2초");
}

// 14 nether fortress ----------------------------------------------------------
{
  const s = content("04 결과", "네더 요새: 블레이즈 막대 모으기", "2026-12-16~17 실행 151~198. 실패 → 원인 → 수정 → 재실행을 48번 반복");
  table(s, [
    ["문제", "원인", "고친 방법"],
    ["피글린에게 사망", "금 장비 없음", "금광석 위치로 가서 금 부츠 제작"],
    ["요새 가는 길에 용암·낭떠러지", "열린 동굴을 가로지름", "단단한 바위 속으로 터널 경로 3번 수정"],
    ["캠프에서 체력이 안 참", "음식 0개, 동물 사냥 0마리", "음식 없으면 숨지 않고 싸움 (죽으면 리스폰으로 회복)"],
    ["블레이즈가 벽 너머에 있음", "캠프 구멍이 벽돌로 막힘", "블레이즈 쪽 벽을 먼저 캐고 공격"],
    ["막대를 안 주움", "줍기 기능이 고기만 찾음", "막대·진주도 줍고, 멀면 터널을 파서 접근"],
    ["갑옷 없다고 집으로 돌아감", "흉갑이 불에 닳아 부서짐", "요새 근처면 그대로 사냥"],
  ], { x: 0.6, y: 1.6, w: 7.6, colW: [2.4, 2.4, 2.8], fontSize: 12 });
  shot(s, "progress_r10_blaze.png", 8.5, 1.6, 4.23, "블레이즈 캠프에서 전투");
  card(s, 8.5, 4.5, 4.23, 2.25, TINT);
  bullets(s, [
    "블레이즈 처치 약 8마리 → 막대 4개 (드롭 확률 약 50%)",
    "서버 로그 전체 사망 218회 (프로젝트 전체)",
  ], 8.75, 4.65, 3.8, 2.0, 14);
}

// 15 honesty ---------------------------------------------------------------------
pres.addSection({ title: "05 정직하게 밝히는 것" });
{
  const s = content("05 정직하게 밝히는 것", "서버 정보와 사람 개입", "결과를 부풀리지 않도록 쓴 곳을 모두 기록 (runs/progress/deviations_manual.jsonl, 9건)");
  table(s, [
    ["항목", "어디서", "이유와 상태"],
    ["서버 정보 읽기 (좌표·블록·인벤토리·몹 위치)", "스크립트 기술, 보상 계산", "계속 사용. 학습 정책의 입력은 화면 픽셀뿐"],
    ["죽어도 아이템 유지", "네더 구간", "사용자 결정으로 켬 (사망 150회 이상에서 장비를 잃지 않게)"],
    ["시간 고정 (낮)", "전체", "사용 중"],
    ["포털 앞 구덩이 메우기 (1회)", "오버월드 포털", "에이전트가 판 구덩이에서 약 30번 막힘"],
    ["네더 리스폰 지점 지정", "블레이즈 캠프", "리스폰 앵커 대신. 매 시도 35분 이동을 없앰"],
    ["/kill로 리스폰 (4회)", "블레이즈 캠프", "갇혔거나 리스폰이 오버월드로 빠졌을 때"],
    ["구조물 위치 (locate)", "요새 위치", "사용 중. 정석은 탐험 (표시)"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [4.0, 2.6, 5.53], fontSize: 12.5 });
}

// 16 dragon plan -------------------------------------------------------------------
pres.addSection({ title: "06 남은 단계" });
{
  const s = content("06 남은 단계", "드래곤 공략을 코드로", "사용자가 정리한 공략(2026-12-17)을 반영. 코드는 작성했고 엔드에서는 아직 실행 전");
  table(s, [
    ["공략", "에이전트 코드"],
    ["엔드 수정을 먼저 없애 회복을 막는다", "clear_crystals: 활이 있으면 포물선 각도를 계산해 수정을 쏨"],
    ["몸통·날개는 피해 감소, 머리를 노린다", "dragon_head: 몸 중심에서 6.5블록 앞(플레이어 쪽 끝)을 조준"],
    ["내려앉을 때 침대 폭발", "bed_bomb: 머리 아래에 침대를 놓고 우클릭 후 물러남"],
    ["블록·물 양동이·황금 사과 챙기기", "end_kit: 활, 화살, 침대, 황금 사과를 만들 수 있는 만큼 제작"],
    ["침대 재료(양털)를 버리지 말 것", "양털·깃털·가위를 버리는 목록에서 뺌"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [5.2, 6.93], fontSize: 13 });
  card(s, 0.6, 5.35, 12.13, 1.4, LIGHT);
  bullets(s, [
    "남은 순서: 블레이즈 막대 3개 더 → 엔더 진주 12개 이상 → 엔더의 눈 12개 → 엔드 포털 → 드래곤",
    "목표 지표: 단계별 도달 시간, 사망 횟수, 사람 개입 횟수",
  ], 0.9, 5.5, 11.6, 1.2, 14);
}

// 17 closing -------------------------------------------------------------------------
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "06 남은 단계" });
  s.addText("정리", { x: 0.9, y: 1.3, w: 11, h: 0.6, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText([
    { text: "강화학습 에이전트: 화면을 보고(관찰), 키보드·마우스로 움직이고(행동), 점수로 배운다(보상)", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "PPO로 나무 캐기 0% → 100% (30/30), 보상 설계로 초반 학습을 앞당김", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "긴 목표는 계층 구조로: 다이아 장비, 포털, 네더 요새, 블레이즈 막대 4개까지", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "남은 과제: 막대·진주 → 엔더의 눈 → 드래곤", options: { bullet: { indent: 18 } } },
  ], { x: 0.9, y: 2.0, w: 11.5, h: 3.0, fontSize: 18, color: WHITE, margin: 0, paraSpaceAfter: 12, isTextBox: true });
  s.addText("코드와 기록: github.com/susie1214/minecraft-rl", { x: 0.9, y: 5.3, w: 11, h: 0.5, fontSize: 16, color: "DCE6F7", margin: 0, isTextBox: true });
  s.addText("감사합니다", { x: 0.9, y: 5.9, w: 11, h: 0.8, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
}

const NOTES = [
  "마인크래프트 강화학습 에이전트 최종 보고입니다. 화면을 보고 키보드와 마우스로 움직이는 에이전트를 만들고, 엔더 드래곤을 목표로 네더 요새까지 진행했습니다.",
  "한눈에 보면, PPO로 학습한 정책이 화면만 보고 나무 캐기를 30판 모두 성공했고, 전체 11단계 중 8단계, 네더 요새까지 왔습니다. 블레이즈 막대는 7개 중 4개를 모았습니다. 드래곤은 아직입니다.",
  "강화학습은 정답 대신 점수로 배우는 방법입니다. 에이전트가 행동하면 게임이 다음 화면과 점수를 돌려주고, 에이전트는 점수가 높아지는 쪽으로 행동 규칙을 고칩니다. 나무 캐기에서는 원목을 얻으면 1점, 한 걸음마다 0.001점을 뺐습니다.",
  "수업에서 배운 알고리즘과 비교하면, Q-learning과 DQN은 직접 쓰지 않았습니다. 화면 픽셀은 상태가 너무 많아서 표로 만들 수 없기 때문입니다. 대신 DQN 논문의 화면 인코더 구조를 가져와 PPO에 붙였습니다. 실제로 학습에 쓴 것은 PPO, 그리고 소 잡기의 모방학습과 DAgger입니다.",
  "PPO는 세 단계를 반복합니다. 게임을 해 보고, 예상보다 좋았는지 계산하고, 좋았던 행동의 확률을 올립니다. 이때 한 번에 너무 많이 바뀌지 않게 변화를 20퍼센트로 자르는 것이 PPO의 핵심입니다.",
  "첫 실험은 좌표 숫자를 입력으로 봇 8마리가 건초 기둥을 캐는 과제였습니다. 6.5분, 약 1만 1천 걸음 만에 성공률이 0에서 100퍼센트가 되었고, 그 뒤에도 걸음 수가 200에서 18까지 줄어들어, PPO 구현과 게임 연결이 제대로 동작함을 확인했습니다.",
  "두 번째는 화면만 보는 픽셀 PPO입니다. 84 곱하기 84 화면 4장을 보고 행동을 고릅니다. 10만 걸음 학습 후 같은 조건 30판 평가에서 30판 모두 성공했고, 무작위 행동은 0판, 계속 공격만 하는 방법은 3판이었습니다.",
  "세 번째는 보상 설계입니다. 나무를 바라보면 점수를 조금 더 주니 초반 학습은 빨라졌지만, 최종 정책은 오히려 걸음 수가 늘었습니다. 보상 설계가 습관을 남긴다는 점을 배웠습니다.",
  "네 번째는 움직이는 소를 잡는 모방학습과 DAgger입니다. 선생은 65퍼센트였지만 학생은 10퍼센트에 그쳤습니다. 짧고 고정된 과제는 PPO로 충분하지만, 길고 변하는 과제는 쪼개야 한다는 결론을 얻었습니다.",
  "드래곤은 몇 시간 뒤에 보상이 한 번 오는 문제라서 순수 강화학습으로 성공한 공개 사례를 찾지 못했습니다. 그래서 계획기, 학습 기술, 스크립트 기술의 세 층으로 나눴습니다.",
  "진행은 강해지기, 확인 전투, 다음 단계의 반복입니다. 철 장비와 다이아몬드 장비를 만들고 포털로 네더에 들어가, 금 부츠를 만들고 요새에 도착해 블레이즈 막대 4개를 모았습니다.",
  "에이전트가 직접 진행한 장면입니다. 철 갑옷, 다이아몬드 장비, 직접 만든 포털, 금 부츠, 네더 요새, 블레이즈 전투입니다.",
  "확인 전투에서는 다이아 장비로 몹 6종 중 5종을 처치했습니다. 크리퍼는 실패했고 그대로 기록했습니다.",
  "네더 요새 구간에서는 48번 실행하며 문제를 하나씩 고쳤습니다. 피글린, 용암, 음식 부족, 벽 너머의 블레이즈, 막대 줍기 같은 문제를 원인부터 찾아 수정했습니다.",
  "결과를 부풀리지 않도록 서버 정보와 사람 개입을 모두 기록했습니다. 학습 정책의 입력은 화면 픽셀뿐이고, 네더 리스폰 지점 지정과 구덩이 메우기 같은 개입은 별도 파일에 9건으로 남겼습니다.",
  "드래곤 공략은 엔드 수정 먼저 제거, 머리 조준, 침대 폭발을 코드로 옮겼습니다. 아직 엔드에서는 실행하지 않았습니다. 남은 순서는 막대 3개, 엔더 진주, 엔더의 눈, 엔드 포털, 드래곤입니다.",
  "정리하면, 관찰, 행동, 보상으로 배우는 강화학습 에이전트를 실제 게임에서 돌렸고, PPO로 나무 캐기를 완전히 학습했으며, 긴 목표는 계층 구조로 네더 요새까지 진행했습니다. 감사합니다.",
];
pres._slides.forEach((s, i) => NOTES[i] && s.addNotes(NOTES[i]));
pres.writeFile({ fileName: process.env.DECK_OUT || path.join(__dirname, "minecraft_rl_final.pptx") }).then((f) => console.log("wrote", f));
