// Builds minecraft_rl_final_v2.pptx (17-slide deck revised 2026-12-18 with the first dragon kill, videos, script).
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
// ---------------------------------------------------------------------------------------------------
// v2 additions. Survival-world (A) status comes from env at build time (runs/progress/stall218.log).
const fs = require("fs");
const VID = (f) => path.join(ROOT, "results", "videos", f);
const EB = (f) => path.join(ROOT, "results", "endB", f);
const A_TIME = process.env.A_TIME || "12-18 15:00";
const A_PEARLS = process.env.A_PEARLS || "6";
const A_STAGE = Number(process.env.A_STAGE || 4);   // 0 장비 1 포털 2 요새 3 막대 4 진주 5 엔드
const A_RUNS = process.env.A_RUNS || "run 151~221";
const A_BLOCK = process.env.A_BLOCK || "엔더 진주 사냥이 느림 (엔더맨이 다가오지 않음, 네더 지형·용암에서 길이 막힘)";
const KEY = new Set([1, 2, 4, 6, 10, 13, 16]);   // 3-minute core slides
const b64 = (f) => "data:image/png;base64," + fs.readFileSync(f).toString("base64");
function lookFor(s, text, x, y, w) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h: 0.42, fill: { color: "FFF4E5" }, line: { color: "FFF4E5" }, rectRadius: 0.06 });
  s.addText([{ text: "이 그림에서 볼 것  ", options: { bold: true, color: ORANGE } }, { text, options: { color: INK } }],
    { x: x + 0.12, y, w: w - 0.2, h: 0.42, fontSize: 12.5, margin: 0, valign: "middle", isTextBox: true });
}
function video(s, file, poster, x, y, w) {
  const h = w * 480 / 854;
  s.addMedia({ type: "video", path: file, cover: b64(poster), x, y, w, h });
  return h;
}
function keyMark(s) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 11.35, y: 0.12, w: 1.4, h: 0.32, fill: { color: GREEN }, line: { color: GREEN }, rectRadius: 0.05 });
  s.addText("3분 핵심", { x: 11.35, y: 0.12, w: 1.4, h: 0.32, fontSize: 11, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
}
const NOTES = [];
let N = 0;
function next(s, note) { N += 1; NOTES.push(note); if (KEY.has(N)) keyMark(s); return s; }

// 1 cover ---------------------------------------------------------------------
pres.addSection({ title: "표지" });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "표지" });
  s.addText("강화학습 개인 프로젝트 · 최종 보고", { x: 0.9, y: 0.7, w: 11, h: 0.45, fontSize: 18, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText("마인크래프트 화면을 보고 나무 캐기를 배운 AI가,\n엔더 드래곤에 도전했습니다", { x: 0.9, y: 1.15, w: 11.8, h: 1.5, fontSize: 34, bold: true, color: WHITE, margin: 0, isTextBox: true });
  const cards = [
    ["나무 캐기 (PPO 학습)", "30 / 30판 성공", "같은 조건 평가 · 무작위 행동 0판 · 공격만 3판"],
    ["드래곤 · 보스전 전용 세이브", "처치 1회", "12-18 12:18 · 장비 지급 · 미리 작성한 규칙(스크립트)이 조종"],
    ["드래곤 · 생존 월드 이어하기", `엔더 진주 ${A_PEARLS}/11`, `네더 · 블레이즈 막대 7 · 엔드 미도달 (${A_TIME} 기준)`],
  ];
  cards.forEach(([t, n, d], i) => {
    const x = 0.9 + i * 3.95;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y: 3.0, w: 3.7, h: 2.3, fill: { color: "2C3A7A" }, line: { color: "2C3A7A" }, rectRadius: 0.08 });
    s.addText(t, { x: x + 0.25, y: 3.12, w: 3.3, h: 0.4, fontSize: 14, color: "9FC3F5", margin: 0, isTextBox: true });
    s.addText(n, { x: x + 0.25, y: 3.55, w: 3.3, h: 0.8, fontSize: 30, bold: true, color: WHITE, margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.25, y: 4.4, w: 3.3, h: 0.8, fontSize: 12.5, color: "DCE6F7", margin: 0, valign: "top", isTextBox: true });
  });
  if (process.env.DECK_PRESENTER) s.addText(process.env.DECK_PRESENTER, { x: 0.9, y: 5.85, w: 7, h: 0.4, fontSize: 16, color: WHITE, margin: 0, isTextBox: true });
  s.addText("2026.12  ·  github.com/susie1214/minecraft-rl", { x: 0.9, y: 6.4, w: 7, h: 0.4, fontSize: 13, color: "9FC3F5", margin: 0, isTextBox: true });
  next(s, "안녕하세요. 저는 마인크래프트 게임 화면을 보고 키보드와 마우스로 움직이는 AI를 만들었어요. " +
    "AI는 연습을 해서 나무 캐기를 배웠고, 같은 시험 30번을 모두 성공했어요. 그다음 목표는 게임의 마지막 보스인 엔더 드래곤이었어요. " +
    `드래곤 전투만 따로 준비한 세이브에서는 드래곤을 한 번 잡았고, 처음부터 이어서 하는 생존 월드에서는 엔더 진주를 ${A_PEARLS}개 모은 데까지 왔어요.`);
}

// 2 summary -------------------------------------------------------------------
pres.addSection({ title: "요약" });
{
  const s = content("요약", "한눈에 보기", "AI가 배운 것은 나무 캐기, 드래곤까지 간 것은 미리 작성한 규칙 + 서버 정보");
  table(s, [
    ["무엇을", "결과", "누가 조종했나", "기준"],
    ["나무 한 개 캐기 (화면만 보고)", "30/30 성공, 평균 9.3행동", "연습해서 익힌 조작 (PPO 정책)", "results/pixel_ppo/eval/eval.json"],
    ["드래곤 · 보스전 전용 세이브", "처치 1회 (전투 시도 5회)", "미리 작성한 규칙 (스크립트)", "12-18 12:18:35, 서버 저장 데이터"],
    ["드래곤 · 생존 월드 이어하기", `네더, 막대 7 · 진주 ${A_PEARLS}/11`, "미리 작성한 규칙 + 서버 정보", `${A_TIME}, ${A_RUNS}`],
    ["새 월드에서 도움 없이 끝까지", "평가 전", "-", "-"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [3.3, 3.0, 3.1, 2.73], fontSize: 13.5 });
  card(s, 0.6, 4.55, 12.13, 2.2);
  heading(s, "핵심 메시지", 0.9, 4.65, 6);
  bullets(s, [
    "짧은 기술(나무 캐기)은 강화학습(PPO)으로 실제로 배웠다: 무작위 0판 → 학습 후 30판",
    "몇 시간짜리 목표(드래곤)는 점수가 너무 늦게 와서, 계획 + 미리 작성한 규칙으로 나눠 진행했다",
    "서버 정보, 사람 개입, 장비 지급, 디버그용 /kill 은 모두 기록하고 성공 횟수에서 구분했다",
  ], 0.9, 5.1, 11.6, 1.6, 14);
  next(s, "한눈에 정리하면 이래요. 나무 캐기는 AI가 연습으로 직접 배웠어요. 드래곤은 너무 먼 목표라서, 다음에 할 일을 정하는 계획과 미리 적어 둔 규칙으로 진행했어요. " +
    "그래서 드래곤 결과는 연습으로 배운 AI의 성적이 아니라, 미리 적어 둔 규칙의 성적이라고 구분해서 말씀드릴게요.");
}

// 3 RL basics -------------------------------------------------------------------
pres.addSection({ title: "01 강화학습" });
{
  const s = content("01 강화학습", "강화학습이란: 해 보고, 점수를 받고, 더 나은 행동을 배운다", "정답을 알려 주지 않아도 점수(보상)만으로 배우는 방법");
  const boxes = [["AI (에이전트)", "신경망\n무엇을 누를지 결정", 0.8, BLUE], ["게임 (환경)", "실제 마인크래프트\n게임 창", 8.73, GREEN]];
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
    ["관찰", "AI가 보는 것", "게임 화면 84×84 픽셀 4장 (움직임을 보려고 연속 4장)"],
    ["행동", "AI가 하는 것", "가만히, 앞, 뒤, 왼쪽 회전, 오른쪽 회전, 공격 (6개)"],
    ["보상", "잘했는지 알려 주는 점수", "원목을 얻으면 +1, 한 걸음마다 −0.001 (빨리 끝내라는 뜻)"],
    ["정책", "상황 → 행동 규칙", "신경망. 학습 전에는 무작위, 학습 후에는 나무로 가서 캠"],
  ], { x: 0.6, y: 4.2, w: 12.13, colW: [1.9, 3.2, 7.03], fontSize: 13 });
  next(s, "강화학습은 정답 대신 점수로 배우는 방법이에요. AI가 키를 누르면 게임이 다음 화면과 점수를 돌려줘요. " +
    "AI는 점수가 높아지는 쪽으로 행동 규칙을 조금씩 고쳐요. 나무 캐기에서는 원목을 얻으면 1점을 줬어요.");
}

// 4 PPO in real scenes -------------------------------------------------------------
{
  const s = content("01 강화학습", "PPO는 이렇게 배웠어요: 실제 장면으로 보기", "CNN = 화면을 읽는 신경망 · PPO = 경험으로 행동 고르는 방법을 고치는 학습 방법");
  pic(s, FIG("stage1_game_view.png"), 0.6, 1.6, 4.3, 480 / 854, "실제 게임 화면 (사람이 보는 화면)");
  s.addShape(pres.shapes.RIGHT_ARROW, { x: 5.0, y: 2.55, w: 0.55, h: 0.4, fill: { color: GREY }, line: { color: GREY } });
  pic(s, FIG("policy_input_4frames.png"), 5.65, 1.95, 7.08, 252 / 1008, "AI가 입력받은 작은 화면 4장 (84×84 컬러, 연속 4장)");
  const steps = [["① 화면 보기", "CNN이 화면 4장을 읽음", BLUE], ["② 행동 고르기", "6가지 중 하나를 확률로 고름", BLUE],
    ["③ 점수 받기", "원목을 얻으면 +1", ORANGE], ["④ 고르는 방법 고치기", "PPO: 예상보다 좋았던 행동을 조금 더 자주", GREEN]];
  steps.forEach(([t, d, c], i) => {
    const x = 0.6 + i * 3.1;
    card(s, x, 4.35, 2.75, 1.45, TINT);
    s.addText(t, { x: x + 0.15, y: 4.45, w: 2.5, h: 0.45, fontSize: 16, bold: true, color: c, margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.15, y: 4.92, w: 2.5, h: 0.8, fontSize: 12.5, color: INK, margin: 0, valign: "top", isTextBox: true });
    if (i < 3) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 2.78, y: 4.9, w: 0.3, h: 0.32, fill: { color: GREY }, line: { color: GREY } });
  });
  card(s, 0.6, 5.95, 12.13, 0.8, "E8F6F1");
  s.addText("발표 한 줄: AI가 여러 번 해 보고, 예상보다 결과가 좋았던 행동을 다음에 조금 더 자주 고르도록 연습했습니다. (512걸음 모으기 → 4번 복습 → 반복, 10만 걸음)",
    { x: 0.85, y: 5.95, w: 11.7, h: 0.8, fontSize: 14, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
  next(s, "왼쪽이 우리가 보는 게임 화면이고, 오른쪽이 AI가 실제로 받은 작은 화면 네 장이에요. " +
    "CNN은 이 화면을 읽는 신경망이고, PPO는 경험을 보고 행동 고르는 방법을 고치는 학습 방법이에요. " +
    "AI는 여러 번 해 보고, 예상보다 결과가 좋았던 행동을 다음에 조금 더 자주 고르도록 연습했어요.");
}

// 5 state PPO ------------------------------------------------------------------
pres.addSection({ title: "02 얼마나 배웠나" });
{
  const s = content("02 얼마나 배웠나", "실험 1: 좌표를 보고 건초 캐기 (상태 PPO)", "입력은 좌표·방향 숫자(서버 정보). 학습 구조가 제대로 도는지 먼저 확인한 단계");
  s.addChart(pres.charts.LINE, [{ name: "성공률", labels: ["2", "3", "4", "5", "6", "7", "8", "9", "10", "11", "14", "18", "22"], values: [0, 11, 20, 33, 47, 63, 74, 79, 95, 100, 100, 100, 100] }], {
    x: 0.6, y: 1.6, w: 7.2, h: 4.4, chartColors: [BLUE], lineSize: 3, lineDataSymbol: "circle", lineDataSymbolSize: 7,
    valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "성공률 (%) · 가로축: 학습 걸음 (천)", ...CHART_TEXT });
  lookFor(s, "약 1.1만 걸음에서 선이 100%에 닿습니다 = 6.5분 만에 다 배움", 0.6, 6.05, 7.2);
  caption(s, "runs_ppo_reach.out, 업데이트(1,024걸음)마다 최근 에피소드 성공률", 0.6, 6.5, 7.2);
  card(s, 8.1, 1.6, 4.63, 5.15);
  heading(s, "결과", 8.4, 1.75, 4);
  bullets(s, [
    "약 1.1만 걸음(6.5분) 만에 성공률 0% → 100%",
    "성공까지 걸음 200 → 약 18걸음",
    "보상: 건초를 캐면 +10, 가까워진 만큼 +, 걸음마다 −0.01",
    "의미: PPO 구현과 게임 연결이 제대로 동작함",
  ], 8.4, 2.25, 4.1, 4.4, 14);
  next(s, "첫 실험은 화면 대신 좌표 숫자를 보고 건초를 캐는 연습이었어요. 6분 반 만에 성공률이 0에서 100퍼센트가 됐어요. " +
    "그래프에서 선이 맨 위에 닿는 곳을 보시면 돼요.");
}

// 6 pixel PPO + video ------------------------------------------------------------------
{
  const s = content("02 얼마나 배웠나", "실험 2: 화면만 보고 나무 캐기 (픽셀 PPO)", "같은 평가 조건 30판 · 나무 근처(화면에 나무가 보이는 곳)에서 시작");
  s.addChart(pres.charts.BAR, [{ name: "평가 30판 성공", labels: ["무작위 행동", "공격만 반복", "PPO"], values: [0, 3, 30] }], {
    x: 0.6, y: 1.55, w: 4.6, h: 3.1, barDir: "col", chartColors: [GREY, GREY, GREEN], varyColors: true, showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: 35, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "30판 중 성공 횟수", ...CHART_TEXT });
  lookFor(s, "PPO 막대만 30에 닿습니다 = 연습 후 매번 성공", 0.6, 4.7, 4.6);
  s.addChart(pres.charts.LINE, [{ name: "성공률", labels: ["10", "20", "31", "41", "51", "61", "72", "82", "92", "100"], values: [16, 78, 90, 92, 92, 96, 100, 100, 100, 96] }], {
    x: 0.6, y: 5.15, w: 4.6, h: 1.65, chartColors: [ORANGE], lineSize: 2.5, lineDataSymbol: "none",
    valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "학습 곡선: 최근 50판 성공률(%) · 걸음(천)", ...CHART_TEXT, titleFontSize: 11 });
  video(s, VID("wood_ppo_vs_random.mp4"), VID("wood_ppo_vs_random_poster.png"), 5.5, 1.55, 7.23);
  card(s, 5.5, 5.7, 7.23, 1.05, TINT);
  s.addText([
    { text: "영상 (클릭하면 재생, 18초): ", options: { bold: true, color: NAVY } },
    { text: "맨손 영상. 학습한 PPO 정책이 조종한 평가 3판(0.5배속) → 무작위 행동 8초. 원목이 아래 핫바에 들어오는 순간을 보세요. 평균 9.3행동 만에 성공", options: {} },
  ], { x: 5.7, y: 5.75, w: 6.9, h: 0.95, fontSize: 12.5, color: INK, margin: 0, valign: "middle", isTextBox: true });
  next(s, "이번에는 화면만 보고 나무를 캐는 연습이에요. 같은 조건으로 30판씩 시험했더니, 아무렇게나 누르면 0판, 공격만 하면 3판, 연습한 AI는 30판 모두 성공했어요. " +
    "모든 판은 나무가 보이는 곳에서 시작했어요. 영상은 맨손으로 나무를 캐는 장면이고, 원목이 아래 칸에 들어오면 성공이에요.");
}

// 7 reward shaping ------------------------------------------------------------------
{
  const s = content("02 얼마나 배웠나", "실험 3: 조준 보상을 더하면? (reward shaping)", "\"나무를 보고 있으면 점수 조금 더\" → 초반은 빨라졌지만 최종 채집은 느려짐");
  s.addChart(pres.charts.BAR, [
    { name: "기본 보상", labels: ["2만 걸음 시점 성공률(%)", "최종 평균 행동 수"], values: [78, 9.3] },
    { name: "조준 보상 추가", labels: ["2만 걸음 시점 성공률(%)", "최종 평균 행동 수"], values: [92, 15.3] }], {
    x: 0.6, y: 1.6, w: 6.6, h: 4.3, barDir: "col", barGrouping: "clustered", chartColors: [BLUE, ORANGE], showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: 100, valGridLine: { color: "E5E8EF", size: 0.5 }, ...CHART_TEXT, showLegend: true, legendPos: "b", legendFontFace: FONT });
  lookFor(s, "왼쪽은 주황이 높고(빨리 배움), 오른쪽도 주황이 높음(더 오래 걸림)", 0.6, 6.0, 6.6);
  table(s, [
    ["", "기본 보상", "조준 보상 추가 (계수 0.2)"],
    ["2만 걸음 성공률", "78%", "92%"],
    ["최종 평가 30판", "30/30, 평균 9.3행동", "30/30, 평균 15.3행동"],
    ["학습 시드", "1개", "1개"],
  ], { x: 7.5, y: 1.6, w: 5.23, colW: [1.7, 1.6, 1.93], fontSize: 12.5 });
  card(s, 7.5, 4.0, 5.23, 2.75);
  bullets(s, [
    "조준 점수는 초반 학습을 앞당겼다",
    "하지만 \"쳐다보기\" 습관이 남아 최종 채집은 9.3 → 15.3행동으로 느려졌다",
    "조준 점수를 서서히 줄이는 실험은 63,064걸음에서 중단, 최종 평가 없음",
  ], 7.75, 4.15, 4.8, 2.5, 13.5);
  next(s, "나무를 바라보기만 해도 점수를 조금 더 주면 어떻게 될까 실험했어요. 처음에는 더 빨리 배웠어요. " +
    "그런데 마지막에는 나무를 쳐다보는 버릇이 남아서, 원목을 얻기까지 9.3번에서 15.3번으로 오히려 더 오래 걸렸어요.");
}

// 8 cow imitation ------------------------------------------------------------------
{
  const s = content("02 얼마나 배웠나", "실험 4: 소 잡기, 따라 하기(BC) + DAgger", "선생(스크립트) 39/60판 성공, 학생 혼자 3/30판: 움직이는 목표는 훨씬 어려웠다");
  s.addChart(pres.charts.BAR, [{ name: "성공률(%)", labels: ["선생 (스크립트)", "라운드 0", "라운드 1", "라운드 2", "라운드 3", "최종 학생 단독"],
    values: [65, 43.3, 33.3, 6.7, 0, 10] }], {
    x: 0.6, y: 1.6, w: 7.4, h: 4.3, barDir: "col", chartColors: [BLUE], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0",
    valAxisMaxVal: 80, valAxisMinVal: 0, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "철 장비로 소 처치 성공률 (%)", ...CHART_TEXT });
  lookFor(s, "맨 왼쪽(선생)과 맨 오른쪽(학생 혼자)의 차이 = 65% 대 10%", 0.6, 6.0, 7.4);
  caption(s, "선생 39/60, 라운드별 30판(13, 10, 2, 0, 중간 라운드는 선생 행동이 50%·25% 섞임), 최종 학생 단독 3/30", 0.6, 6.45, 7.4);
  card(s, 8.3, 1.6, 4.43, 5.15);
  heading(s, "배운 점", 8.6, 1.75, 4);
  bullets(s, [
    "나무는 가만히 있지만 소는 움직여서, 적은 시범으로는 따라 하기가 잘 안 됨",
    "학생끼리 비교: 단독 평가는 최종 3/30",
    "결론: 짧고 고정된 과제는 PPO, 길고 변하는 과제는 쪼개야 함 → 계층 구조",
  ], 8.6, 2.25, 3.95, 4.4, 14);
  next(s, "소 잡기는 선생 역할의 규칙을 보고 따라 하는 방법으로 가르쳤어요. 선생은 60번 중 39번 잡았지만, 학생 혼자서는 30번 중 3번만 잡았어요. " +
    "소가 계속 움직여서 따라 하기가 어려웠어요.");
}

// 9 who did what ------------------------------------------------------------------
pres.addSection({ title: "03 누가 무엇을 했나" });
{
  const s = content("03 누가 무엇을 했나", "AI가 배운 것과 코드로 해결한 것", "드래곤처럼 긴 목표는 세 층으로 나눔. 초록 표시 = 실제로 사용한 구성");
  const layers = [
    ["상위 계획기", "'다음에 할 일'을 고른다", "나무 → 돌 → 철 → 포털 → 네더 → 막대 → 진주 → 엔드 (고정 순서, 스크립트)", "사용", GREEN],
    ["학습 정책", "'연습해서 익힌 조작'을 한다", "나무 캐기 PPO (30/30), 소 잡기 BC/DAgger (3/30). 드래곤 경로에서는 아직 안 씀", "실험에서 사용", BLUE],
    ["스크립트", "'미리 작성한 규칙'을 실행한다", "이동·굴 파기·제작·전투·수정 사격·철창 제거. 드래곤 전투 행동 100%", "사용", GREEN],
    ["실패 기억 · 재계획", "실패 이유를 기억하고 다시 고른다", "이번에는 사람(개발자)이 로그를 보고 코드를 고쳐 대신함", "향후 계획", GREY],
  ];
  layers.forEach(([t, r, d, tag, c], i) => {
    const y = 1.6 + i * 1.2;
    card(s, 0.6, y, 12.13, 1.05, i === 3 ? LIGHT : TINT);
    s.addText(t, { x: 0.85, y: y + 0.1, w: 2.6, h: 0.45, fontSize: 17, bold: true, color: NAVY, margin: 0, isTextBox: true });
    s.addText(r, { x: 0.85, y: y + 0.55, w: 2.9, h: 0.4, fontSize: 12.5, color: BLUE, margin: 0, isTextBox: true });
    s.addText(d, { x: 3.9, y: y + 0.1, w: 6.9, h: 0.85, fontSize: 13, color: INK, margin: 0, valign: "middle", isTextBox: true });
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 11.0, y: y + 0.3, w: 1.55, h: 0.45, fill: { color: c }, line: { color: c }, rectRadius: 0.06 });
    s.addText(tag, { x: 11.0, y: y + 0.3, w: 1.55, h: 0.45, fontSize: 12, bold: true, color: WHITE, align: "center", valign: "middle", margin: 0, isTextBox: true });
  });
  caption(s, "스크립트 구간은 서버 정보(좌표·블록·몹 위치)를 읽음. 학습 정책의 입력은 화면뿐", 0.6, 6.45, 12);
  next(s, "드래곤처럼 긴 목표는 세 층으로 나눴어요. 계획기는 다음에 할 일을 고르고, 학습 정책은 연습해서 익힌 조작을 하고, 스크립트는 미리 적어 둔 규칙대로 움직여요. " +
    "솔직히 말하면 드래곤 전투의 모든 행동은 스크립트가 골랐어요. 실패를 기억하고 스스로 다시 계획하는 기능은 아직 계획 단계라서, 이번에는 제가 로그를 보고 고쳤어요.");
}

// 10 dragon progress with real screenshots ---------------------------------------
pres.addSection({ title: "04 드래곤 도전" });
{
  const s = content("04 드래곤 도전", "드래곤까지의 진행도: 실제 화면", `파란 테두리 = 생존 월드에서 도달 (${A_TIME}) · 초록 테두리 = 보스전 전용 세이브에서만 도달`);
  const st = [
    ["장비 제작", "progress_r4_diamond_inventory.png", "철 29개 제련, 다이아 장비"],
    ["포털", "progress_r6_portal.png", "흑요석으로 직접 쌓고 점화"],
    ["네더 요새", "progress_r10_fortress.png", "요새 도착 (위치는 서버 조회)"],
    ["블레이즈 막대", "progress_r10_blaze.png", "막대 7개 확보 (필요 6)"],
    ["엔더 진주", "progress_r10_enderman.png", `진주 ${A_PEARLS}/11 (진행 중)`],
    ["엔드", "endB_after_crystals.png", "보스전 세이브만: 수정 제거 후"],
  ];
  const w = 3.9;
  st.forEach(([t, f, d], i) => {
    const x = 0.6 + (i % 3) * 4.12, y = 1.55 + Math.floor(i / 3) * 2.62;
    const reachedA = i <= A_STAGE && i < 5 || (i === 4 && A_STAGE >= 4);
    const color = i === 5 ? GREEN : (reachedA ? BLUE : GREY);
    const h = w * 480 / 854;
    s.addShape(pres.shapes.RECTANGLE, { x: x - 0.05, y: y + 0.33, w: w + 0.1, h: h + 0.1, fill: { color: WHITE }, line: { color, width: 3 } });
    s.addImage({ path: MS(f), x, y: y + 0.38, w, h });
    s.addText(`${i + 1}. ${t}`, { x, y, w: 2.2, h: 0.32, fontSize: 14, bold: true, color, margin: 0, isTextBox: true });
    s.addText(d, { x: x + 1.9, y, w: 2.0, h: 0.32, fontSize: 10.5, color: MUTED, align: "right", margin: 0, isTextBox: true });
  });
  caption(s, "모든 장면은 에이전트 실행 중 저장한 실제 캡처 (results/milestones). 생존 월드의 엔드·드래곤 구간은 아직 촬영할 장면이 없음", 0.6, 6.85, 12.1);
  next(s, "드래곤까지 가는 길을 여섯 단계로 나눴어요. 장비를 만들고, 포털을 세우고, 네더 요새에 가서 블레이즈 막대를 모았어요. " +
    `지금은 엔더 진주를 모으는 중이고 11개 중 ${A_PEARLS}개를 모았어요. 마지막 엔드 사진은 보스전 전용 세이브에서 찍은 거예요.`);
}

// 11 checkpoint fights ----------------------------------------------------------
{
  const s = content("04 드래곤 도전", "확인 전투: 다이아 장비로 몹 6종 중 5종 처치", "단계마다 강해졌는지 몹과 싸워 확인. 처치 판정은 게임 처치 통계");
  s.addChart(pres.charts.BAR, [{ name: "처치 시간(초)", labels: ["거미", "좀비", "마녀", "엔더맨", "스켈레톤"], values: [2.0, 2.2, 3.5, 5.5, 19.4] }], {
    x: 0.6, y: 1.6, w: 6.2, h: 4.1, barDir: "bar", chartColors: [GREEN], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
    valAxisMinVal: 0, valAxisMaxVal: 22, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "다이아 장비 처치 시간 (초)", ...CHART_TEXT });
  lookFor(s, "막대가 짧을수록 빨리 잡음. 스켈레톤(활)이 가장 오래 걸림", 0.6, 5.8, 6.2);
  caption(s, "크리퍼: 60초 안에 처치 못 함 (실패도 그대로 기록)", 0.6, 6.3, 6.2);
  shot(s, "checkpoint_enderman_fight.png", 7.3, 1.6, 5.2, "엔더맨 (체력 38) 5.5초");
  shot(s, "checkpoint_witch_fight.png", 7.3, 5.0, 2.5, "마녀 3.5초");
  shot(s, "checkpoint_zombie_fight.png", 10.0, 5.0, 2.5, "좀비 2.2초");
  next(s, "장비를 만들 때마다 몹과 싸워서 정말 강해졌는지 확인했어요. 다이아 장비로 여섯 종류 중 다섯 종류를 잡았고, 크리퍼는 못 잡아서 실패로 적었어요.");
}

// 12 nether fortress ----------------------------------------------------------
{
  const s = content("04 드래곤 도전", "네더 요새: 블레이즈 막대 모으기", "실행 151~216에서 실패 → 원인 → 수정 → 재실행을 반복 (막대 7개 확보)");
  table(s, [
    ["문제", "원인", "고친 방법"],
    ["피글린에게 사망", "금 장비 없음", "금광석으로 금 부츠 제작"],
    ["요새 가는 길에 용암·낭떠러지", "열린 동굴을 가로지름", "단단한 바위 속으로 터널"],
    ["캠프에서 체력이 안 참", "음식 0개", "음식 없으면 숨지 않고 싸움 (죽으면 근처 리스폰)"],
    ["블레이즈가 벽 너머에 있음", "캠프 구멍이 막힘", "블레이즈 쪽 벽을 먼저 캐고 공격"],
    ["막대를 안 주움", "줍기 기능이 고기만 찾음", "막대·진주도 줍고, 멀면 터널로 접근"],
    ["엔더맨에게 계속 짐", "갑옷 0, 엔더맨 키 3블록", "머리 위 지붕을 놓고 다리를 공격"],
  ], { x: 0.6, y: 1.6, w: 7.6, colW: [2.4, 2.4, 2.8], fontSize: 12 });
  shot(s, "progress_r10_blaze.png", 8.5, 1.6, 4.23, "블레이즈 캠프에서 전투");
  card(s, 8.5, 4.5, 4.23, 2.25, TINT);
  bullets(s, [
    "블레이즈 막대 7개 (12-18 11:33 서버 조회)",
    `엔더 진주 ${A_PEARLS}개 / 필요 11개 (${A_TIME})`,
    "네더 리스폰 지점 지정 등 개입은 15번 슬라이드에 기록",
  ], 8.75, 4.65, 3.8, 2.0, 13.5);
  next(s, "네더 요새에서는 블레이즈라는 몹을 잡아 막대를 모았어요. 길을 잃거나 용암에 빠지는 문제가 많아서, 실패할 때마다 이유를 찾아 고쳤어요. 막대는 필요한 6개보다 많은 7개를 모았어요.");
}

// 13 boss video ----------------------------------------------------------------
{
  const s = content("04 드래곤 도전", "보스전 영상: 드래곤 처치 (보스전 전용 세이브)", "장비를 지급한 전투 직전 세이브에서 시작 · 미리 작성한 규칙(스크립트)이 조종");
  video(s, VID("dragon_B5d_kill.mp4"), VID("dragon_B5d_kill_poster.png"), 0.6, 1.55, 8.2);
  card(s, 9.1, 1.55, 3.63, 5.2, TINT);
  heading(s, "영상 보는 법 (110초)", 9.3, 1.65, 3.3, NAVY, 15);
  bullets(s, [
    "앞부분 8배속: 화살로 수정 8개, 기둥에 블록을 쌓아 철창 2개를 깨고 수정 제거",
    "뒷부분 2배속: 드래곤이 가운데에 내려앉으면 머리를 검으로 공격",
    "화면 위 보스 체력 바가 줄어드는 것을 보세요",
    "조종: 스크립트 100%, PPO 0걸음, 게임 안 사람 조작 0회",
    "12:18:35 사망 연출 → 서버 저장 데이터 dragon_killed 0→1",
  ], 9.3, 2.1, 3.3, 4.6, 12);
  caption(s, "results/videos/dragon_B5d_kill.mp4 (원본 녹화 B5d.mp4 + B5d_cont.mp4를 배속 편집). 3분 발표에서는 뒷부분 20초만 재생", 0.6, 6.25, 8.2);
  next(s, "이 영상은 드래곤 전투 직전 상태로 장비를 갖춰 시작한 보스전이에요. 조종은 미리 적어 둔 규칙이 했어요. " +
    "먼저 화살로 수정을 부수고, 철창에 갇힌 수정은 블록을 쌓아 올라가 철창을 깬 다음 쐈어요. 그다음 드래곤이 내려앉을 때 머리를 공격했어요. 위쪽 보스 체력 바가 줄어드는 걸 보세요.");
}

// 14 what was hard: HP chart ------------------------------------------------------
function hpSeries(files) {
  const pts = []; let t0 = null;
  for (const f of files) {
    for (const r of fs.readFileSync(EB(f), "utf8").trim().split(/\r?\n/).slice(1)) {
      const [t, hp] = r.split(",");
      if (!hp || hp === "none" || hp === "err") continue;
      const [h, m, sec] = t.split(":").map(Number);
      const ts = h * 3600 + m * 60 + sec;
      if (t0 === null) t0 = ts;
      pts.push([(ts - t0) / 60, Number(hp)]);
    }
  }
  return pts;
}
function bucket(pts, step, maxMin) {
  const labels = [], vals = [];
  for (let m = 0; m <= maxMin; m += step) {
    const near = pts.filter((p) => Math.abs(p[0] - m) < step / 2);
    labels.push(m.toFixed(0)); vals.push(near.length ? Math.round(near.reduce((a, p) => a + p[1], 0) / near.length) : null);
  }
  return { labels, vals };
}
{
  const s = content("04 드래곤 도전", "무엇이 어려웠나: 드래곤이 체력을 다시 채움", "철창 속 수정 2개가 회복시킴 → 철창을 깨고 제거하자 처치");
  const fail = bucket(hpSeries(["endB_B3_hp.csv"]), 0.5, 8);
  const win = bucket(hpSeries(["endB_B5d_hp.csv", "endB_B5d_cont_hp.csv"]), 0.5, 8);
  s.addChart(pres.charts.LINE, [
    { name: "시도 B3 (철창 수정 2개 남음)", labels: fail.labels, values: fail.vals },
    { name: "시도 B5d (수정 10개 모두 제거)", labels: win.labels, values: win.vals }], {
    x: 0.6, y: 1.55, w: 7.4, h: 4.3, chartColors: [RED, GREEN], lineSize: 3, lineDataSymbol: "none",
    valAxisMinVal: 0, valAxisMaxVal: 200, valAxisMajorUnit: 50, ...CHART_TEXT, showLegend: true, legendPos: "b", legendFontFace: FONT,
    showTitle: true, title: "드래곤 체력 · 가로축: 전투 시작 후 분", catAxisLabelFrequency: 2 });
  lookFor(s, "빨간 선은 내려갔다 다시 200으로 올라가고, 초록 선만 0까지 내려감", 0.6, 5.9, 7.4);
  caption(s, "1초 간격 체력 기록 results/endB/endB_*_hp.csv (서버 조회, 채점 전용). B5d는 판정 오류로 한 번 재시작해 이어 붙임", 0.6, 6.4, 7.4);
  shot(s, "endB_after_crystals.png", 8.3, 1.55, 4.43, "수정 사격 직후 화면");
  card(s, 8.3, 4.3, 4.43, 2.45);
  bullets(s, [
    "관찰: B3는 착지 때 200→162까지 깎았지만 40초 뒤 189로 회복",
    "원인(추정): 화살이 못 들어가는 철창 속 수정 2개",
    "수정: 기둥 옆에 블록을 쌓아 올라가 철창을 깨고, 내려와 28블록 거리에서 사격 (1회 97초)",
  ], 8.5, 4.4, 4.1, 2.3, 12.5);
  next(s, "가장 어려웠던 건 드래곤이 체력을 다시 채우는 문제였어요. 빨간 선을 보면 체력을 깎아도 다시 200으로 올라가요. " +
    "철창에 갇힌 수정 두 개가 드래곤을 치료하고 있었어요. 철창을 깨고 수정을 없애자, 초록 선처럼 체력이 0까지 내려갔어요.");
}

// 15 usage record -----------------------------------------------------------------
pres.addSection({ title: "05 실제 사용 기록" });
{
  const s = content("05 실제 사용 기록", "서버 정보 · 사람 개입 · 텔레포트 · 전용 세이브", "결과를 부풀리지 않도록 실제로 쓴 것을 모두 기록 (runs/progress/deviations_manual.jsonl 13건 외)");
  table(s, [
    ["항목", "실제 사용", "어디에", "성공 집계"],
    ["서버 좌표·블록·몹 위치 읽기", "계속 사용", "스크립트 기술 (경로, 전투 조준, 수정·철창 판별)", "포함, 조건으로 표시"],
    ["죽어도 아이템 유지 · 낮 고정", "생존 월드 전체", "사용자 결정 (12-13, 12-14)", "생존 월드 조건으로 승계"],
    ["사람 개입 (구덩이 메우기, 리스폰 지점 지정 등)", "13건 기록", "생존 월드 네더 구간", "생존 월드 결과에 표시"],
    ["/kill (갇힘 해소·리스폰 재설정)", "9건", "생존 월드", "처치·성공 횟수에서 제외"],
    ["스트롱홀드 텔레포트 (이동 보조)", "허용 1회, 아직 0회 사용", "진주 11개 확보 후 1,700블록 이동 대신", "결과명에 '이동 보조' 표기"],
    ["보스전 전용 세이브 (장비 지급)", "1개 마스터, 시도마다 복원", "드래곤 전투 B", "'장비 지급 전투 성공'으로 별도 집계"],
    ["디버그용 드래곤 /kill", "0회", "-", "제외 (사용 안 함)"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [3.5, 2.4, 3.8, 2.43], fontSize: 12 });
  caption(s, "학습 정책(PPO)의 입력은 화면뿐. 보스전 체력 기록은 판정·그래프 전용이며 조종에 쓰지 않음", 0.6, 6.5, 12);
  next(s, "공정하게 보이도록 도움 받은 부분을 모두 적었어요. 스크립트는 게임 서버에서 위치 정보를 읽었고, 생존 월드에서는 사람이 13번 도와줬어요. " +
    "갇혔을 때 쓴 /kill은 성공 횟수에 넣지 않았어요. 보스전은 장비를 주고 시작한 세이브라서 따로 세었어요.");
}

// 16 did we kill the dragon? ------------------------------------------------------
pres.addSection({ title: "06 결론" });
{
  const s = content("06 결론", "그래서 드래곤을 잡았나요?",
    "네, 보스전 전용 세이브에서 1번 잡았어요. 처음부터 이어 하는 생존 월드에서는 아직이에요.");
  shot(s, "endB_dragon_dead.png", 0.6, 1.6, 4.6, "보스전 처치 직후 (12-18 12:18)");
  table(s, [
    ["", "보스전 전용 세이브 (B)", "생존 월드 이어하기 (A)"],
    ["기준 시각", "12-18 12:18:35", A_TIME],
    ["시작 조건", "전투 직전 복제 세이브, 철 갑옷·검·활·화살 지급", "run 151부터 이어서, 아이템 유지·낮 고정"],
    ["시도 횟수", "전투 5회 (시작 실패 3회 별도)", A_RUNS],
    ["실제 도달", "드래곤 처치 1회", `네더 · 막대 7 · 진주 ${A_PEARLS}/11`],
    ["조종", "스크립트 100% · PPO 0", "스크립트 + 서버 정보 · PPO 0"],
    ["막힌 이유", "-", A_BLOCK],
  ], { x: 5.5, y: 1.6, w: 7.23, colW: [1.35, 2.94, 2.94], fontSize: 12 });
  card(s, 0.6, 4.6, 4.6, 2.15, TINT);
  bullets(s, [
    "PPO 역할: 나무 캐기를 화면만 보고 배움 (30/30)",
    "스크립트 역할: 드래곤 경로와 전투 전부",
    "다음 검증: 엔더 진주 모으기, 블레이즈 막대 줍기를 PPO로 바꿔 같은 시험으로 비교",
  ], 0.8, 4.7, 4.3, 2.0, 12.5);
  caption(s, "보스전 판정: 드래곤 개체 4회 연속 부재 + ender_dragon_fight.dat dragon_killed 0→1 + 영상. 디버그용 /kill 처치 0회", 5.5, 6.45, 7.2);
  next(s, "그래서 드래곤을 잡았냐고요? 드래곤 전투 직전 상태에서 장비를 받고 시작한 세이브에서, 다섯 번째 전투에서 미리 적어 둔 규칙이 드래곤을 잡았어요. " +
    `처음부터 이어 하는 생존 월드에서는 아직 못 잡았고, 엔더 진주 11개 중 ${A_PEARLS}개를 모은 데서 멈췄어요. ` +
    "연습으로 배운 AI는 나무 캐기를 해냈고, 다음에는 진주 모으기 같은 기술도 연습으로 배우게 하는 게 목표예요.");
}

// 17 closing -------------------------------------------------------------------------
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "06 결론" });
  s.addText("정리", { x: 0.9, y: 1.1, w: 11, h: 0.6, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText([
    { text: "화면을 보고(관찰), 키보드·마우스로 움직이고(행동), 점수로 배우는(보상) 강화학습 에이전트", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "PPO로 나무 캐기 0판 → 30판 성공. 조준 보상은 초반만 빠르게, 최종은 더 느리게", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "드래곤: 보스전 전용 세이브에서 처치 1회 (미리 작성한 규칙)", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: `생존 월드: 네더 요새·블레이즈 막대 7·엔더 진주 ${A_PEARLS}/11까지`, options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "다음: 연습으로 배운 기술을 드래곤 경로에 하나씩 넣고, 같은 시험으로 비교", options: { bullet: { indent: 18 } } },
  ], { x: 0.9, y: 1.8, w: 11.5, h: 3.4, fontSize: 18, color: WHITE, margin: 0, paraSpaceAfter: 12, isTextBox: true });
  s.addText("코드와 기록: github.com/susie1214/minecraft-rl", { x: 0.9, y: 5.4, w: 11, h: 0.5, fontSize: 16, color: "DCE6F7", margin: 0, isTextBox: true });
  s.addText("감사합니다", { x: 0.9, y: 5.95, w: 11, h: 0.8, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
  next(s, "정리하면, 강화학습으로 나무 캐기를 배운 AI에서 시작해서, 미리 적어 둔 규칙의 도움으로 보스전 세이브에서는 드래곤까지 잡았어요. " +
    "다음에는 연습으로 배운 기술을 하나씩 늘려 가겠습니다. 감사합니다.");
}

// appendix ---------------------------------------------------------------------------
pres.addSection({ title: "부록" });
{
  const s = content("부록", "부록 A. 알고리즘: 무엇을 썼고, 무엇을 안 썼나", "교수님 질문 대비. 사용 여부는 코드 기준");
  table(s, [
    ["알고리즘", "쉬운 설명", "이 프로젝트"],
    ["Q-learning", "상태마다 행동 점수 표를 채움", "사용 안 함. 화면 픽셀은 상태가 너무 많아 표로 못 만듦"],
    ["DQN", "Q 표 대신 신경망", "알고리즘은 안 씀. 화면 인코더(CNN, 84×84 4장) 구조만 PPO에 사용"],
    ["PPO", "행동 확률을 직접 고침, 새·옛 정책 확률 비율을 목표식에서 자름(clip)", "사용: 상태 PPO, 픽셀 PPO, 보상 설계 실험"],
    ["Actor-Critic, GAE", "정책과 가치를 함께 학습", "PPO 안에 포함 (γ 0.99, λ 0.95)"],
    ["BC, DAgger", "선생 따라 하기, 학생 장면에 선생 정답 달기", "소 잡기 (선생 39/60, 학생 단독 3/30)"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [2.2, 4.6, 5.33], fontSize: 12.5 });
  next(s, "부록: 알고리즘 비교표입니다. 질문이 있을 때 사용합니다.");
}
{
  const s = content("부록", "부록 B. PPO 설정값", "train_pixel_ppo.py 기준");
  table(s, [
    ["설정", "값", "뜻"],
    ["한 번에 모으는 걸음 (rollout)", "512", "이만큼 해 보고 한 번 고침"],
    ["반복 학습", "4 에포크 × 미니배치 128", "같은 데이터를 4번 나눠 봄"],
    ["학습률", "0.00025", "한 번에 고치는 크기"],
    ["할인율 γ / GAE λ", "0.99 / 0.95", "먼 미래 보상을 얼마나 반영할지"],
    ["클리핑 ε", "0.2", "확률 비율이 1±0.2 밖이면 목표식에서 더 이득을 주지 않음 (실제 확률이 항상 ±20% 안이라는 뜻은 아님)"],
    ["엔트로피 계수", "0.01", "탐험 유도"],
    ["입력 / 행동", "84×84 컬러 4장 / 6개", "가만히, 앞, 뒤, 좌회전, 우회전, 공격"],
    ["총 학습", "10만 걸음, 약 460분", "보상 설계 실험은 약 160분"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [3.3, 3.0, 5.83], fontSize: 12.5 });
  next(s, "부록: PPO 설정값입니다.");
}
{
  const s = content("부록", "부록 C. 보스전 시도 기록 (12-18)", "results/endB/endB_result.md");
  table(s, [
    ["시도", "시각", "결과", "최저 체력", "남은 수정", "다음에 바꾼 것"],
    ["B1", "11:43", "중단", "200", "10", "화살 공기저항 반영, 철창 수정 건너뜀"],
    ["B2", "11:47-11:53", "미처치", "113.5", "4", "머리/몸통 자동 전환, 수정 재사격"],
    ["B3", "11:54-12:01", "미처치", "156.2", "2", "철창 제거 기능"],
    ["B4", "12:03-12:05", "중단", "200", "2", "블록 쌓기 재시도·하강"],
    ["B5·B5b·B5c", "12:06-12:10", "시작 실패", "200", "10", "실행 방식 변경 (전투 시도에 미포함)"],
    ["B5d", "12:11-12:18", "처치", "0", "0", "판정 오류 1회 → 같은 세이브에서 이어서 처치"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [1.5, 1.6, 1.3, 1.3, 1.3, 5.13], fontSize: 12 });
  caption(s, "보스전 마스터 세이브: 체력 200, 수정 10개. 시도마다 새로 복원. 플레이어 발전과제 kill_dragon은 12-12에 이미 있어 증거로 쓰지 않음", 0.6, 6.0, 12);
  next(s, "부록: 보스전 시도별 기록입니다.");
}

pres._slides.forEach((s, i) => NOTES[i] && s.addNotes(NOTES[i]));
const OUTF = process.env.DECK_OUT || path.join(__dirname, "minecraft_rl_final_v2.pptx");
pres.writeFile({ fileName: OUTF }).then((f) => {
  const lines = ["마인크래프트 강화학습 에이전트 · 발표 대본 (슬라이드별)", `기준: 생존 월드 ${A_TIME}, 보스전 12-18 12:18`, "",
    "[3분 발표] 표시된 슬라이드만 순서대로 말하면 약 3분입니다 (영상은 뒷부분 20초만).", ""];
  NOTES.forEach((n, i) => {
    lines.push(`${i + 1}번 슬라이드${KEY.has(i + 1) ? " [3분 발표]" : ""}`);
    lines.push(n, "");
  });
  const txt = OUTF.replace(/\.pptx$/, "_대본.txt");
  fs.writeFileSync(txt, "﻿" + lines.join("\r\n"), "utf8");
  console.log("wrote", f, "and", txt);
});
