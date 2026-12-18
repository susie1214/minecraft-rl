// Builds minecraft_dragon_presentation.pptx: the Ender Dragon progression (get stronger -> checkpoint fight -> repeat).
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
pres.title = "마인크래프트 엔더 드래곤 에이전트";
pres.author = "susie1214";

pres.defineSlideMaster({ title: "COVER", background: { color: NAVY }, objects: [] });
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { text: { text: "강화학습 개인 프로젝트 · 엔더 드래곤 에이전트", options: { x: 0.6, y: 7.02, w: 6, h: 0.3, fontSize: 10, color: MUTED, fontFace: FONT, margin: 0 } } },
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

// 1 cover ---------------------------------------------------------------------
pres.addSection({ title: "표지" });
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "표지" });
  s.addText("강화학습 개인 프로젝트 · 진행 보고", { x: 0.9, y: 1.7, w: 11, h: 0.5, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText("엔더 드래곤까지 가는 마인크래프트 에이전트", { x: 0.9, y: 2.25, w: 11.8, h: 1.1, fontSize: 40, bold: true, color: WHITE, margin: 0, isTextBox: true });
  s.addText("강해지기 → 몹으로 확인 → 다시 강해지기: 일반 월드에서 나무부터 네더까지", { x: 0.9, y: 3.4, w: 11.5, h: 0.5, fontSize: 20, color: "DCE6F7", margin: 0, isTextBox: true });
  shot(s, "progress_r7_nether_arrival.png", 8.6, 4.35, 3.9);
  if (process.env.DECK_PRESENTER) s.addText(process.env.DECK_PRESENTER, { x: 0.9, y: 5.9, w: 7, h: 0.4, fontSize: 16, color: WHITE, margin: 0, isTextBox: true });
  s.addText("2026.12  ·  github.com/susie1214/minecraft-rl", { x: 0.9, y: 6.35, w: 7, h: 0.4, fontSize: 13, color: "9FC3F5", margin: 0, isTextBox: true });
}

// 2 summary -------------------------------------------------------------------
pres.addSection({ title: "요약" });
{
  const s = content("요약", "한눈에 보기", "실제 게임 클라이언트를 키보드·마우스로 조작해 네더까지 도달 (드래곤은 아직)");
  const stats = [
    ["7 / 10", "단계 도달", "나무 → 돌 → 철 → 다이아 → 포털 도구 → 포털 → 네더"],
    ["1 → 7", "공격력", "맨손 1에서 다이아몬드 검 7까지"],
    ["0 → 18", "방어력", "철 갑옷 15, 다이아 흉갑·레깅스로 18 (강도 4)"],
  ];
  stats.forEach(([n, l, d], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.75, 3.9, 2.55, TINT);
    s.addText(n, { x: x + 0.3, y: 1.9, w: 3.4, h: 1.0, fontSize: 48, bold: true, color: NAVY, margin: 0, isTextBox: true });
    s.addText(l, { x: x + 0.3, y: 2.9, w: 3.4, h: 0.4, fontSize: 17, bold: true, color: BLUE, margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.3, y: 3.35, w: 3.4, h: 0.8, fontSize: 13, color: MUTED, margin: 0, valign: "top", isTextBox: true });
  });
  card(s, 0.6, 4.6, 12.13, 2.15);
  heading(s, "핵심 메시지", 0.9, 4.72, 6);
  bullets(s, [
    "순수 강화학습만으로는 소 잡기도 어려웠다 (모방 학생 정책 10%). 그래서 기술을 쪼개 조합하는 구조로 바꿈",
    "단계마다 장비를 만들고, 그 장비로 몹과 싸워 강해졌는지 확인한 뒤 다음 단계로 감",
    "다이아몬드 21개를 9.6분에 캐는 등 채굴·제작은 빨라졌고, 남은 병목은 이동 중 사망(익사·용암)",
  ], 0.9, 5.15, 11.6, 1.55, 14);
}

// 3 research ------------------------------------------------------------------
pres.addSection({ title: "01 조사와 설계" });
{
  const s = content("01 조사와 설계", "먼저 조사한 것: 드래곤을 잡은 에이전트는 어떻게 했나", "웹 검색 2026-12-12 기준. 순수 강화학습 성공 사례는 찾지 못함");
  table(s, [
    ["사례", "드래곤", "방식", "입력"],
    ["Gemini Argon 에이전트 (arXiv 2610.22319)", "예 (27시간, 사망 605회)", "코딩 에이전트가 봇 코드를 작성, 엔더의 눈 궤적 교차로 요새 계산", "게임 내부 정보"],
    ["AltoClef (2021)", "예 (프로젝트 주장)", "작업을 작은 과제로 쪼갠 스크립트 봇", "게임 내부 정보"],
    ["VPT (OpenAI 2022)", "아니오", "영상 7만 시간 모방 + PPO, 다이아 곡괭이 2.5%", "화면 + 키보드·마우스"],
    ["DreamerV3 (Nature 2025)", "아니오", "세계 모델 강화학습, 다이아몬드까지", "화면"],
    ["Plan4MC (2023)", "아니오", "기술을 PPO로 학습, 기술 그래프 위에서 계획", "화면"],
  ], { x: 0.6, y: 1.65, w: 12.13, colW: [3.4, 2.2, 4.6, 1.93], fontSize: 12.5 });
  card(s, 0.6, 5.5, 12.13, 1.25, TINT);
  s.addText("결론: 드래곤까지 간 사례는 모두 \"기술을 쪼개서 조합\"한다. 이 프로젝트도 기술 라이브러리 + 계획 + 학습 기술 구조를 택했다.",
    { x: 0.9, y: 5.5, w: 11.6, h: 1.25, fontSize: 16, bold: true, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
}

// 4 architecture --------------------------------------------------------------
{
  const s = content("01 조사와 설계", "에이전트 구조", "조작은 항상 실제 게임 창에 키보드·마우스 입력. 서버 정보를 쓰는 곳은 모두 표시");
  table(s, [
    ["층", "역할", "방법", "쓰는 정보"],
    ["계획기", "다음 기술 선택 (나무 → 돌 → 철 …)", "아이템 의존관계 그래프, 단계별 라운드", "인벤토리 (서버 정보, 표시)"],
    ["스크립트 기술", "이동, 굴 파기, 채굴, 레시피북 조합, 화로, 포털", "목표를 계산해 키보드·마우스로 실행", "좌표·주변 블록 (서버 정보, 표시)"],
    ["학습 기술", "몹 처치 (소 실험)", "PPO, 모방학습(BC), DAgger", "화면 픽셀"],
    ["확인 전투", "장비가 충분한지 시험", "몹을 향해 회전·접근, 검 재사용 0.65초마다 클릭", "몹 위치 (서버 정보, 표시)"],
  ], { x: 0.6, y: 1.65, w: 12.13, colW: [1.9, 3.7, 3.8, 2.73], fontSize: 13 });
  card(s, 0.6, 4.75, 5.9, 2.0);
  heading(s, "실제 조작", 0.9, 4.85, 5);
  bullets(s, ["Windows SendInput으로 키·마우스 입력", "레시피북 검색은 한글 입력, 결과 칸 Shift+클릭", "창 크기 854×480, 다른 창 사용 중이면 대기"], 0.9, 5.3, 5.4, 1.4, 13);
  card(s, 6.83, 4.75, 5.9, 2.0);
  heading(s, "서버 정보 (RCON, 표시 대상)", 7.13, 4.85, 5.5);
  bullets(s, ["좌표·시선, 인벤토리, 블록 종류 (F3 화면과 비슷한 정보)", "처치 판정은 게임 자체 처치 통계", "구조물 위치(locate)는 정석 전환 후 사용 중지"], 7.13, 5.3, 5.4, 1.4, 13);
}

// 5 cow imitation -------------------------------------------------------------
{
  const s = content("01 조사와 설계", "첫 시도: 화면만 보고 소 잡기 (모방학습 + DAgger)", "선생 스크립트를 따라 배운 픽셀 정책은 선생보다 크게 낮았다");
  s.addChart(pres.charts.BAR, [{ name: "성공률(%)", labels: ["선생 (스크립트)", "DAgger 0회", "DAgger 1회", "DAgger 2회", "DAgger 3회", "최종 학생"],
    values: [65, 43.3, 33.3, 6.7, 0, 10] }], {
    x: 0.6, y: 1.6, w: 7.4, h: 4.9, barDir: "col", chartColors: [BLUE], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0",
    valAxisMaxVal: 80, valAxisMinVal: 0, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "철 장비로 소 처치 성공률 (%)", ...CHART_TEXT });
  caption(s, "선생 39/60, DAgger 각 30판(13, 10, 2, 0), 최종 학생 3/30", 0.6, 6.55, 7.4);
  card(s, 8.3, 1.6, 4.43, 5.15);
  heading(s, "배운 점", 8.6, 1.75, 4);
  bullets(s, [
    "소가 움직이고 거리가 바뀌는데, 적은 데이터로는 \"가까이 가서 때리기\"를 일반화하지 못함",
    "DAgger를 반복할수록 오히려 나빠짐 (선생 교정 데이터가 학생 분포와 어긋남)",
    "사용자 피드백: \"소만 잡지 말고 강해지는 게 더 중요\"",
    "→ 몹 처치는 확인용 시험으로 두고, 장비 성장 루프로 방향 전환",
  ], 8.6, 2.25, 3.95, 4.4, 14);
}

// 6 loop ----------------------------------------------------------------------
pres.addSection({ title: "02 진행 방식" });
{
  const s = content("02 진행 방식", "진행 방식: 강해지기 → 확인 전투 → 다시 강해지기", "사용자 결정 (2026-12-12). 몹은 목표가 아니라 강해졌는지 재는 기준");
  const steps = [["강해지기", "광물 채굴, 장비 제작", BLUE], ["확인 전투", "그 장비로 더 강한 몹과 싸움", ORANGE], ["다음 단계", "통과하면 다음 광물·차원으로", GREEN]];
  steps.forEach(([t, d, c], i) => {
    const x = 0.8 + i * 4.15;
    card(s, x, 1.75, 3.5, 1.55, TINT);
    badge(s, i + 1, x + 0.25, 1.95, c);
    s.addText(t, { x: x + 0.9, y: 1.9, w: 2.5, h: 0.55, fontSize: 19, bold: true, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
    s.addText(d, { x: x + 0.3, y: 2.55, w: 3.0, h: 0.6, fontSize: 13, color: MUTED, margin: 0, isTextBox: true });
    if (i < 2) s.addShape(pres.shapes.RIGHT_ARROW, { x: x + 3.6, y: 2.3, w: 0.45, h: 0.45, fill: { color: GREY }, line: { color: GREY } });
  });
  table(s, [
    ["단계", "만드는 것", "확인 몹"],
    ["나무·돌", "곡괭이, 검, 화로", "(소 실험)"],
    ["철", "철 곡괭이·검, 철 갑옷 전체", "좀비, 스켈레톤, 거미"],
    ["다이아몬드", "다이아 곡괭이·검, 흉갑·레깅스", "좀비, 스켈레톤, 거미, 엔더맨, 마녀, 크리퍼"],
    ["네더", "블레이즈 막대, 엔더 진주 → 엔더의 눈", "엔더맨, 블레이즈 (진행 중)"],
    ["엔드", "침대, 활·화살, 엔드 석재 발판", "엔더 드래곤 (계획)"],
  ], { x: 0.8, y: 3.65, w: 11.75, colW: [2.2, 5.0, 4.55], fontSize: 13 });
}

// 7 results table -------------------------------------------------------------
pres.addSection({ title: "03 결과" });
{
  const s = content("03 결과", "단계별 결과", "모든 수치는 마지막 성공 실행 기준. 실패한 실행은 수정 후 다시 실행");
  table(s, [
    ["단계", "결과", "걸린 시간", "공격력", "방어력"],
    ["1 나무", "나무 곡괭이·검 (3회 실행)", "1.1 ~ 1.4분", "4", "0"],
    ["2 돌", "돌 곡괭이·검, 화로 (첫 실행은 실패, 재실행)", "0.4분", "5", "0"],
    ["3 철", "철광석 채굴, 29개 제련, 철 장비 전체", "35.1분", "6", "15"],
    ["4 다이아몬드", "21개 채굴, 곡괭이·검·흉갑·레깅스", "9.6분 (채굴)", "7", "18"],
    ["5 포털 도구", "양동이, 부싯돌과 부시 (자갈 → 부싯돌)", "1.0분 (수정 후)", "-", "-"],
    ["6 포털", "폐허 포털에서 흑요석 10개, 4×5 틀 건설 후 점화", "약 41분 이동 + 건설", "-", "-"],
    ["7 네더", "네더 진입 (진홍빛 숲)", "점화 후 1분", "-", "-"],
  ], { x: 0.6, y: 1.65, w: 12.13, colW: [1.9, 5.6, 2.3, 1.15, 1.18], fontSize: 13.5 });
  caption(s, "공격력·방어력: 게임 속성값을 서버에서 읽음 (표시). 시간은 각 라운드 기록(log.jsonl)", 0.6, 6.45, 12);
}

// 8 growth charts ---------------------------------------------------------------
{
  const s = content("03 결과", "장비 성장: 단계마다 공격력과 방어력이 올라감", "확인 전투를 통과한 뒤에만 다음 단계로 넘어감");
  const labels = ["맨손", "나무", "돌", "철", "다이아"];
  s.addChart(pres.charts.BAR, [{ name: "공격력", labels, values: [1, 4, 5, 6, 7] }], {
    x: 0.6, y: 1.6, w: 5.9, h: 4.6, barDir: "col", chartColors: [ORANGE], showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: 8, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "공격력 (검)", ...CHART_TEXT });
  s.addChart(pres.charts.BAR, [{ name: "방어력", labels, values: [0, 0, 0, 15, 18] }], {
    x: 6.83, y: 1.6, w: 5.9, h: 4.6, barDir: "col", chartColors: [BLUE], showValue: true, dataLabelPosition: "outEnd",
    valAxisMinVal: 0, valAxisMaxVal: 20, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "방어력 (갑옷)", ...CHART_TEXT });
  caption(s, "다이아 단계 방어력 18 = 다이아 흉갑·레깅스 + 철 투구·부츠, 방어 강도 4", 0.6, 6.35, 12);
}

// 9 milestone images ------------------------------------------------------------
{
  const s = content("03 결과", "단계별 장면", "에이전트가 직접 만든 장비 (게임 화면 캡처)");
  const w = 4.1;
  shot(s, "progress_r1_wood_tools.png", 2.2, 1.55, w, "1 나무: 첫 나무 곡괭이·검");
  shot(s, "progress_r3_iron_inventory.png", 7.0, 1.55, w, "3 철: 철 갑옷 전체 착용");
  shot(s, "progress_r4_diamond_inventory.png", 2.2, 4.25, w, "4 다이아몬드: 다이아 흉갑·레깅스");
  shot(s, "progress_r6_portal.png", 7.0, 4.25, w, "6 포털: 직접 쌓은 틀에 불을 붙임");
}

// 10 checkpoint fights ----------------------------------------------------------
{
  const s = content("03 결과", "확인 전투: 다이아 장비로 6종 중 5종 처치", "몹 소환은 시험 준비 과정 (표시). 처치 판정은 게임 처치 통계");
  s.addChart(pres.charts.BAR, [{ name: "처치 시간(초)", labels: ["거미", "좀비", "마녀", "엔더맨", "스켈레톤"], values: [2.0, 2.2, 3.5, 5.5, 19.4] }], {
    x: 0.6, y: 1.6, w: 6.2, h: 3.9, barDir: "bar", chartColors: [GREEN], showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0",
    valAxisMinVal: 0, valAxisMaxVal: 22, valGridLine: { color: "E5E8EF", size: 0.5 }, showTitle: true, title: "다이아 장비 처치 시간 (초)", ...CHART_TEXT });
  table(s, [
    ["장비", "결과"],
    ["철", "좀비 2.9초, 스켈레톤 3.6초, 거미 1.9초"],
    ["다이아", "크리퍼: 60초 안에 처치 못 함, 체력 9 잃음 (실패)"],
  ], { x: 0.6, y: 5.65, w: 6.2, colW: [1.1, 5.1], fontSize: 12.5 });
  shot(s, "checkpoint_enderman_fight.png", 7.3, 1.6, 5.2, "엔더맨 (체력 38) 5.5초");
  shot(s, "checkpoint_witch_fight.png", 7.3, 5.0, 2.5, "마녀 3.5초");
  shot(s, "checkpoint_zombie_fight.png", 10.0, 5.0, 2.5, "좀비 2.2초");
}

// 11 portal & nether ------------------------------------------------------------
{
  const s = content("03 결과", "포털을 만들고 네더에 들어감", "흑요석은 폐허 포털에서 캐고, 틀은 터널을 판 뒤 쌓아 점화");
  shot(s, "progress_r6_portal.png", 0.6, 1.6, 5.9, "점화된 네더 포털 (프레임 x −521~−518, y 65~69)");
  shot(s, "progress_r7_nether_arrival.png", 6.83, 1.6, 5.9, "네더 도착: 진홍빛 숲");
  card(s, 0.6, 5.3, 12.13, 1.45);
  bullets(s, [
    "흑요석: 양동이로 용암을 굳히는 방법은 물·용암 위치 문제로 실패 → 자연 생성된 폐허 포털의 흑요석을 캠",
    "이동: 폐허 포털까지 703블록 중 약 400블록을 40분간 걸었고, 나머지 306블록은 순간이동 (아래 정석 기록에 표시)",
  ], 0.9, 5.45, 11.6, 1.25, 14);
}

// 12 failures -------------------------------------------------------------------
pres.addSection({ title: "04 실패와 정석" });
{
  const s = content("04 실패와 정석", "실패에서 고친 것", "실패 → 원인 분석 → 기술 수정 → 다시 실행. 서버 로그 기준 전체 사망 20회");
  table(s, [
    ["실패", "원인", "수정"],
    ["레시피에서 엉뚱한 판자 선택", "레시피북에 만들 수 없는 것도 보임", "\"제작 가능만\" 필터 자동 켜기"],
    ["맨손으로 돌을 캠", "손상된 도구의 인벤토리 정보를 못 읽음", "중괄호 깊이로 나누는 파서"],
    ["인벤토리 가득 참", "주운 블록이 쌓여 제작·줍기 막힘", "필요 없는 블록 버리고 물러서기"],
    ["숨은 자갈을 못 캠", "모서리 뒤 블록을 조준", "보이는 면의 중심을 조준, 옆을 먼저 팜"],
    ["익사 15회", "늪 지형, 물속에서 길 찾기", "마른 땅 찾기, 수면 수영, 숨 관리"],
    ["용암 사망 4회", "네더에서 블록 검사가 오버월드 좌표를 조회", "플레이어 차원에서 검사, 앞쪽 용암·낭떠러지 감지"],
    ["크리퍼 거짓 처치", "폭발로 사라진 것을 처치로 셈", "게임 처치 통계로 판정"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [2.8, 4.5, 4.83], fontSize: 13 });
}

// 13 honesty ---------------------------------------------------------------------
{
  const s = content("04 실패와 정석", "정석 원칙과 지금까지 쓴 편의 기능", "사용자 지시 (2026-12-13): \"꼼수 말고 정석으로\". 이후로는 아래 중지 항목을 쓰지 않음");
  table(s, [
    ["항목", "어디서", "지금 상태"],
    ["순간이동 306블록", "폐허 포털까지 이동", "중지. 사망 후 포털까지 약 530블록도 걸어서 이동 중"],
    ["구조물 위치 찾기 (locate)", "폐허 포털, 네더 요새·숲 위치", "중지"],
    ["몹 소환", "확인 전투 준비", "중지. 네더에서는 자연 생성 몹만 사냥"],
    ["몹 자연 생성 끄기, 시간 고정", "학습·채굴 중", "다시 켬"],
    ["부활 지점 지정 (명령 1회)", "작업장 근처", "남아 있음. 정석은 침대로 지정"],
    ["죽어도 아이템 유지", "전체 실행", "끔 (12-13). 숙련자 기본 규칙대로, 죽으면 그 자리에 떨어진 장비를 회수"],
    ["서버 정보 읽기 (좌표·블록·인벤토리)", "전체 실행", "계속 사용, 발표에 표시"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [3.6, 3.4, 5.13], fontSize: 13 });
  caption(s, "사람의 수정: 실패할 때마다 코드를 고쳐 다시 실행함. 결과 수치는 마지막 성공 실행 기준", 0.6, 6.45, 12);
}

// 14 dragon plan -------------------------------------------------------------------
pres.addSection({ title: "05 남은 단계" });
{
  const s = content("05 남은 단계", "드래곤 공략을 에이전트 행동으로 바꾸기", "국내 공략글(2026-09)·위키 공략 참고. 수치는 26.4 게임에서 다시 확인할 예정");
  table(s, [
    ["공략 내용", "에이전트 행동"],
    ["엔더의 눈은 던질 때 20%가 깨지고, 틀에 미리 박힌 눈이 평균 약 1.2개", "엔더 진주 목표를 12개가 아니라 14~16개로"],
    ["엔드 수정 10개 중 2개는 철창 안, 살아 있으면 드래곤 회복", "8개는 활로 원거리, 2개는 기둥을 쌓아 올라가 부숨"],
    ["흙·돌 기둥은 드래곤이 부숨", "발판은 엔드 석재·흑요석으로 쌓기"],
    ["내려앉은 드래곤에게 화살은 튕김", "내려앉았을 때는 검으로 근접 공격"],
    ["몸통 피해가 크게 줄어 \"사실상 체력 800\"", "침대 폭발이 효율적 → 양털 모으기 단계 추가"],
    ["엔더맨은 쳐다보면 적대, 섬 가장자리는 튕겨 떨어짐", "시선 피하기 또는 조각된 호박, 섬 중앙에서만 싸움"],
  ], { x: 0.6, y: 1.6, w: 12.13, colW: [6.3, 5.83], fontSize: 13 });
  caption(s, "피해 감소 공식은 글 안에서 앞뒤가 맞지 않음(65% vs 75%), 머리 피해 버그 수정 주장은 확인 못 함", 0.6, 6.45, 12);
}

// 15 next steps ----------------------------------------------------------------------
{
  const s = content("05 남은 단계", "남은 단계", "지금 위치: 네더에서 사망 후 오버월드에서 포털로 돌아가는 중");
  const steps = [
    ["8 네더", "호글린으로 음식, 터널로 뒤틀린 숲 이동, 엔더맨 사냥 → 진주 14~16개", ORANGE],
    ["9 요새", "네더 요새에서 블레이즈 막대 7개 이상, 엔더의 눈 제작", ORANGE],
    ["10 엔드 요새", "엔더의 눈 두 번 던져 궤적 교차로 위치 계산, 포털 활성화", GREY],
    ["11 드래곤", "수정 파괴 → 내려앉을 때 침대 폭발·검 공격 → 처치 화면 캡처", GREY],
  ];
  steps.forEach(([t, d, c], i) => {
    const y = 1.7 + i * 1.12;
    card(s, 0.6, y, 12.13, 0.95, i === 0 ? TINT : LIGHT);
    badge(s, i + 1, 0.85, y + 0.22, c);
    s.addText(t, { x: 1.55, y, w: 2.6, h: 0.95, fontSize: 18, bold: true, color: NAVY, valign: "middle", margin: 0, isTextBox: true });
    s.addText(d, { x: 4.2, y, w: 8.3, h: 0.95, fontSize: 14, color: INK, valign: "middle", margin: 0, isTextBox: true });
  });
  caption(s, "목표 지표: 단계별 도달 시간, 사망 횟수, 사람 개입 횟수", 0.6, 6.3, 12);
}

// 16 closing -------------------------------------------------------------------------
{
  const s = pres.addSlide({ masterName: "COVER", sectionTitle: "05 남은 단계" });
  s.addText("정리", { x: 0.9, y: 1.3, w: 11, h: 0.6, fontSize: 20, color: "9FC3F5", margin: 0, isTextBox: true });
  s.addText([
    { text: "실제 게임을 키보드·마우스로 조작해 나무부터 네더까지 7단계를 직접 진행", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "강해지기 → 확인 전투 루프로 공격력 1→7, 방어력 0→18, 다이아 장비로 몹 5종 처치", options: { bullet: { indent: 18 }, breakLine: true } },
    { text: "남은 과제: 정석 규칙으로 네더 자원 확보, 요새 찾기, 드래곤 처치", options: { bullet: { indent: 18 } } },
  ], { x: 0.9, y: 2.1, w: 11.5, h: 2.7, fontSize: 20, color: WHITE, margin: 0, paraSpaceAfter: 12, isTextBox: true });
  s.addText("코드와 기록: github.com/susie1214/minecraft-rl", { x: 0.9, y: 5.2, w: 11, h: 0.5, fontSize: 16, color: "DCE6F7", margin: 0, isTextBox: true });
  s.addText("감사합니다", { x: 0.9, y: 5.9, w: 11, h: 0.8, fontSize: 32, bold: true, color: WHITE, margin: 0, isTextBox: true });
}

// speaker notes (발표 대본), one per slide in order ------------------------------------
const NOTES = [
  "이번 발표는 마인크래프트에서 엔더 드래곤을 잡는 것을 목표로 한 에이전트의 진행 보고입니다. 나무 캐기 실험에서 출발해, 일반 월드에서 장비를 만들며 강해지는 방식으로 네더까지 왔습니다.",
  "한눈에 보면, 전체 열 단계 중 네더 진입까지 일곱 단계를 진행했습니다. 공격력은 맨손 1에서 다이아몬드 검 7로, 방어력은 0에서 18로 올랐습니다. 아직 드래곤은 잡지 못했다는 점을 먼저 말씀드립니다.",
  "시작하기 전에 드래곤을 실제로 잡은 에이전트를 조사했습니다. 성공한 사례는 모두 게임 내부 정보를 쓰고, 기술을 잘게 나눠 조합하는 구조였습니다. 순수 강화학습으로 성공한 공개 사례는 찾지 못했습니다. 그래서 저도 기술을 나누는 구조를 선택했습니다.",
  "에이전트는 네 층입니다. 계획기가 다음 기술을 고르고, 스크립트 기술이 이동·채굴·제작을 하고, 학습 기술은 몹 처치를 배웁니다. 조작은 언제나 실제 게임 창에 키보드와 마우스 입력으로 합니다. 좌표나 블록 정보처럼 서버에서 읽는 정보는 사람이 화면으로 보는 것보다 많은 정보라서, 쓰는 곳을 모두 표시했습니다.",
  "처음에는 화면만 보고 소를 잡는 정책을 모방학습과 DAgger로 학습했습니다. 선생 스크립트는 65퍼센트였지만, 학생 정책은 10퍼센트에 그쳤고 DAgger를 반복할수록 오히려 나빠졌습니다. 이 결과와 '강해지는 것이 더 중요하다'는 피드백으로 방향을 바꿨습니다.",
  "바꾼 방식은 강해지기, 확인 전투, 다시 강해지기의 반복입니다. 광물을 캐서 장비를 만들고, 그 장비로 더 강한 몹과 싸워 통과하면 다음 단계로 갑니다. 몹 처치는 목표가 아니라 강해졌는지 재는 기준입니다.",
  "단계별 결과입니다. 나무는 1분 남짓, 철은 35분에 철 29개를 제련해 철 장비 전체를 만들었고, 다이아몬드는 9.6분에 21개를 캤습니다. 포털 도구와 포털을 만든 뒤 네더에 들어갔습니다. 수치는 모두 마지막 성공 실행 기준입니다.",
  "같은 결과를 공격력과 방어력 그래프로 보면 단계마다 올라가는 것이 보입니다. 다이아 단계 방어력 18은 다이아 흉갑과 레깅스, 철 투구와 부츠를 합친 값입니다.",
  "에이전트가 직접 만든 장비 화면입니다. 왼쪽 위가 첫 나무 도구, 오른쪽 위가 철 갑옷 전체, 아래는 다이아몬드 장비와 직접 쌓아 불을 붙인 포털입니다.",
  "확인 전투 결과입니다. 다이아 장비로 거미, 좀비, 마녀, 엔더맨, 스켈레톤을 처치했습니다. 크리퍼는 처음에 폭발로 사라진 것을 처치로 잘못 셌고, 게임 처치 통계로 다시 재보니 실패였습니다. 실패도 그대로 기록했습니다.",
  "포털은 흑요석이 필요한데, 용암을 굳히는 방법이 실패해서 자연 생성된 폐허 포털의 흑요석을 캤습니다. 이동 중 306블록은 순간이동을 썼고, 이것은 다음 장에서 정석 기록으로 따로 밝힙니다.",
  "실패에서 고친 것들입니다. 레시피 선택, 손상된 도구 인식, 인벤토리 정리, 조준 같은 문제를 하나씩 고쳤습니다. 서버 로그 기준 사망은 모두 20번이고, 대부분 익사와 용암이었습니다. 특히 네더에서 블록 검사가 오버월드 좌표를 보고 있던 버그를 찾아 고쳤습니다.",
  "정석 원칙입니다. 순간이동, 구조물 위치 찾기, 몹 소환은 이제 쓰지 않습니다. 사망 후에도 포털까지 걸어서 돌아가고 있습니다. 죽어도 아이템 유지도 숙련자 규칙대로 껐습니다. 명령으로 정한 부활 지점은 아직 남아 있어서 표시해 두었습니다.",
  "드래곤 공략은 공략글을 참고해 에이전트 행동으로 바꿨습니다. 엔더 진주는 여유 있게 14에서 16개, 엔드 수정은 활과 기둥 오르기, 드래곤은 침대 폭발과 근접 공격으로 계획합니다. 공략 수치 중 확인되지 않은 것은 게임에서 다시 잴 예정입니다.",
  "남은 단계는 네 개입니다. 네더에서 엔더 진주와 블레이즈 막대를 모으고, 엔더의 눈으로 요새를 찾고, 마지막으로 드래곤과 싸웁니다. 단계별 도달 시간, 사망 횟수, 사람 개입 횟수를 함께 기록하겠습니다.",
  "정리하면, 실제 게임을 키보드와 마우스로 조작해 네더까지 일곱 단계를 진행했고, 강해지기와 확인 전투 루프로 장비를 성장시켰습니다. 남은 과제는 정석 규칙으로 드래곤까지 가는 것입니다. 감사합니다.",
];
pres._slides.forEach((s, i) => NOTES[i] && s.addNotes(NOTES[i]));

pres.writeFile({ fileName: process.env.DECK_OUT || path.join(__dirname, "minecraft_dragon_presentation.pptx") }).then((f) => console.log("wrote", f));
