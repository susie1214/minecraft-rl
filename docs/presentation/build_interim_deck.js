// Interim deck: pixel-track tree chopping. Numbers come from the latest training log, copied to results/interim/.
// Run: node build_interim_deck.js
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.join(__dirname, "..", "..");
const FIG = (f) => path.join(ROOT, "results", "figures", f);
const INT = (f) => path.join(ROOT, "results", "interim", f);
const ASSET = (f) => path.join(__dirname, "assets", f);
const jsonl = (p) => fs.readFileSync(p, "utf8").trim().split(/\r?\n/).filter(Boolean).map((l) => JSON.parse(l));

const NAVY = "1E2761", BLUE = "257DE0", ORANGE = "F47230", GREEN = "00A37A", GREY = "8A93A6";
const INK = "1F2430", MUTED = "5B6170", LIGHT = "F3F5F9", TINT = "E8F0FC", WHITE = "FFFFFF";
const FONT = "Malgun Gothic";

// data ------------------------------------------------------------------------
fs.mkdirSync(INT(""), { recursive: true });
fs.copyFileSync(path.join(ROOT, "runs", "pixel_ppo", "log.jsonl"), INT("pixel_log.jsonl"));
const log = jsonl(INT("pixel_log.jsonl"));
const eps = log.filter((r) => "episode" in r);
const upd = log.filter((r) => "update_at_step" in r);
const steps = eps.length ? eps[eps.length - 1].step : 0;
const wins = eps.filter((r) => r.success);
const minutes = log.length ? Math.round(log[log.length - 1].minutes) : 0;
const bare = jsonl(path.join(ROOT, "runs", "pixel_ppo_barehand", "log.jsonl")).filter((r) => "episode" in r);
const axe1 = jsonl(path.join(ROOT, "runs", "pixel_ppo_axe_try1", "log.jsonl")).filter((r) => "episode" in r);
const axe9 = jsonl(path.join(ROOT, "runs", "pixel_ppo_axe_9act", "log.jsonl")).filter((r) => "episode" in r);
const axe9upd = jsonl(path.join(ROOT, "runs", "pixel_ppo_axe_9act", "log.jsonl")).filter((r) => "update_at_step" in r);
const vdir = path.join(ROOT, "runs", "pixel_ppo", "videos");
const latestVid = fs.existsSync(vdir) ? fs.readdirSync(vdir).filter((f) => f.endsWith(".mp4")).sort().pop() : null;
const VIDS = [...(latestVid ? [[`pixel_ppo/videos/${latestVid}`, `본 학습(철도끼) ${parseInt(latestVid.match(/\d+/)[0], 10)}번째 판`]] : []), ["pixel_ppo_barehand/videos/train_ep00050.mp4", "이전 실행(맨손 조건) 50번째 판, 학습 초반 행동"]];
const vid = VIDS.map(([v, l]) => [path.join(ROOT, "runs", v), l]).find(([p]) => fs.existsSync(p));
const video = vid && vid[0];

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = "마인크래프트 에이전트 중간발표";
pres.author = "susie1214";
pres.defineSlideMaster({ title: "COVER", background: { color: NAVY }, objects: [] });
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: WHITE },
  objects: [
    { image: { x: 0.6, y: 1.42, w: 12.13, h: 0.05, path: ASSET("divider.png") } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 12.13, h: 0.62, fontSize: 28, bold: true, color: NAVY, fontFace: FONT, margin: 0, valign: "middle", align: "left" }, text: "" } },
    { placeholder: { options: { name: "kicker", type: "body", x: 0.6, y: 0.95, w: 12.13, h: 0.4, fontSize: 15, color: BLUE, fontFace: FONT, margin: 0, valign: "middle" }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.55, h: 0.3, fontSize: 10, color: MUTED, fontFace: FONT, align: "right" },
});
const content = (title, kicker) => {
  const s = pres.addSlide({ masterName: "CONTENT" });
  s.addText(title, { placeholder: "title" });
  s.addText(kicker, { placeholder: "kicker" });
  return s;
};
const card = (s, x, y, w, h, fill = LIGHT) => s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: fill }, rectRadius: 0.08 });
const text = (s, t, x, y, w, h, o = {}) => s.addText(t, { x, y, w, h, fontSize: 15, color: INK, margin: 0, isTextBox: true, valign: "top", ...o });
const bullets = (s, items, x, y, w, h, size = 16) => s.addText(items.map((t, i) => ({ text: t, options: { bullet: { indent: 14 }, breakLine: i < items.length - 1 } })),
  { x, y, w, h, fontSize: size, color: INK, margin: 0, valign: "top", paraSpaceAfter: 10, isTextBox: true });
const stat = (s, v, l, x, y, w, color = BLUE, fill = LIGHT) => {
  card(s, x, y, w, 1.5, fill);
  text(s, v, x, y + 0.12, w, 0.8, { fontSize: 32, bold: true, color, align: "center", valign: "middle" });
  text(s, l, x + 0.1, y + 0.95, w - 0.2, 0.45, { fontSize: 13, color: MUTED, align: "center" });
};
const arrow = (s, x1, y1, x2, y2) => s.addShape(pres.shapes.LINE, { x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1) || 0.001, h: Math.abs(y2 - y1) || 0.001, flipH: x2 < x1, flipV: y2 < y1, line: { color: BLUE, width: 2.5, endArrowType: "triangle" } });

// 1 cover
{
  const s = pres.addSlide({ masterName: "COVER" });
  text(s, "강화학습 개인 프로젝트 · 중간발표", 0.9, 1.7, 11, 0.5, { fontSize: 20, color: "9FC3F5" });
  text(s, "마인크래프트 나무 캐기 에이전트", 0.9, 2.25, 11.5, 1.1, { fontSize: 44, bold: true, color: WHITE });
  text(s, "게임 화면을 보고, 키보드·마우스로 움직이며, 원목을 얻으면 점수를 받아 스스로 배우기", 0.9, 3.4, 11.5, 0.5, { fontSize: 19, color: "DCE6F7" });
  s.addImage({ path: ASSET("divider.png"), x: 0.9, y: 4.15, w: 7.5, h: 0.05 });
}

// 2 goal
{
  const s = content("목표: 눈앞의 나무에서 원목 1개 얻기", "성공하면 +1점, 30초(150번 행동) 안에 못 하면 실패");
  s.addImage({ path: FIG("pixel_episode_start_hud.png"), x: 0.6, y: 1.8, w: 7.4, h: 4.16 });
  text(s, "시작 화면 예시 (도끼 지급 전 시험 학습 장면): 나무 2~4칸 앞, 방향은 매번 조금씩 다름", 0.6, 6.05, 7.4, 0.4, { fontSize: 12, color: MUTED });
  card(s, 8.3, 1.8, 4.43, 4.65, TINT);
  text(s, "한 판의 규칙", 8.55, 1.95, 4, 0.45, { fontSize: 18, bold: true, color: NAVY });
  bullets(s, [
    "손에 철도끼를 들고 시작",
    "0.2초마다 행동 6개 중 1개 선택",
    "원목이 인벤토리에 들어오면 성공 (+1)",
    "150번 안에 못 하면 실패",
    "끝나면 위치를 바꿔 새 판",
  ], 8.55, 2.5, 4, 3.8);
}

// 3 structure diagram
{
  const s = content("학습 구조: 관찰 → 행동 → 보상 → PPO 학습", "한 바퀴가 0.2초, 512번 돌 때마다 뇌(신경망)를 한 번 고침");
  const boxes = [
    ["① 관찰", "게임 화면 캡처\n84x84 크기 4장", 0.8, 1.95, BLUE],
    ["② 행동", "CNN 정책이 6개 중 선택\n키보드·마우스로 실행", 4.85, 1.95, BLUE],
    ["③ 보상", "원목 +1\n매 행동 -0.001", 8.9, 1.95, ORANGE],
    ["④ PPO 학습", "512번 경험이 모이면\n좋았던 행동 확률 ↑", 4.85, 4.55, NAVY],
  ];
  boxes.forEach(([t, d, x, y, c]) => {
    card(s, x, y, 3.6, 1.8, c === ORANGE ? "FDEEE6" : TINT);
    text(s, t, x + 0.2, y + 0.15, 3.2, 0.5, { fontSize: 20, bold: true, color: c });
    text(s, d, x + 0.2, y + 0.7, 3.2, 1.0, { fontSize: 14 });
  });
  arrow(s, 4.45, 2.85, 4.8, 2.85);
  arrow(s, 8.5, 2.85, 8.85, 2.85);
  arrow(s, 10.7, 3.8, 8.5, 5.2);
  arrow(s, 4.8, 5.45, 2.6, 3.8);
  text(s, "게임이 바뀜\n(나무가 깨짐)", 10.85, 4.15, 2.0, 0.8, { fontSize: 12, color: MUTED });
  text(s, "고친 정책으로\n다시 관찰", 1.0, 4.55, 2.4, 0.8, { fontSize: 12, color: MUTED });
  s.addImage({ path: FIG("policy_input_4frames.png"), x: 8.9, y: 5.75, w: 3.83, h: 0.96 });
  text(s, "AI가 실제로 보는 입력", 8.9, 5.45, 3.83, 0.3, { fontSize: 11, color: MUTED });
}

// 4 actions & reward, easy
{
  const s = content("AI가 할 수 있는 것과 점수 규칙", "사람과 같은 조작만 사용, 게임 내부 좌표는 AI에게 주지 않음");
  const acts = ["가만히", "앞으로 (W)", "뒤로 (S)", "왼쪽 15°", "오른쪽 15°", "공격 (왼쪽 버튼)"];
  acts.forEach((a, i) => {
    const x = 0.6 + (i % 3) * 2.55, y = 1.85 + Math.floor(i / 3) * 1.0;
    card(s, x, y, 2.4, 0.82, i === 5 ? "FDEEE6" : TINT);
    text(s, a, x, y, 2.4, 0.82, { fontSize: 15, bold: true, color: NAVY, align: "center", valign: "middle" });
  });
  text(s, "행동 6개. 처음엔 위·아래 보기와 점프까지 9개였지만, 나무가 눈높이에 있어 필요 없고 하늘만 보는 시간이 길어져 뺌", 0.6, 3.95, 7.5, 0.9, { fontSize: 13, color: MUTED });
  card(s, 8.6, 1.85, 4.13, 4.8);
  text(s, "점수 규칙", 8.85, 2.0, 3.7, 0.45, { fontSize: 18, bold: true, color: NAVY });
  bullets(s, [
    "원목을 얻으면 +1, 판 종료",
    "행동 하나마다 -0.001 → 빨리 캘수록 이득",
    "공격이나 이동 자체엔 점수 없음 (점수만 노리는 꼼수 방지)",
    "점수 계산은 서버가 인벤토리를 세서 함",
  ], 8.85, 2.55, 3.7, 4.0, 15);
  card(s, 0.6, 5.45, 7.5, 1.2, LIGHT);
  text(s, "도끼를 주는 이유: 맨손은 원목 1개에 약 3초(15번), 도끼는 약 0.5초(3번)", 0.85, 5.45, 7.1, 1.2, { fontSize: 14, valign: "middle" });
}

// 5 progress so far (training numbers)
{
  const s = content("학습 현황", "학습 로그에서 그대로 집계한 실제 결과");
  stat(s, `${steps.toLocaleString()}`, "행동 횟수 (스텝)", 0.6, 1.8, 2.9);
  stat(s, `${eps.length}판`, "플레이한 판 수", 3.68, 1.8, 2.9);
  stat(s, `${wins.length}회`, "성공 횟수 (원목 획득)", 6.76, 1.8, 2.9, wins.length ? GREEN : ORANGE, wins.length ? "E8F5EF" : "FDEEE6");
  stat(s, `${upd.length}회`, "PPO 업데이트 (512스텝마다)", 9.84, 1.8, 2.89);
  const rows = [
    [{ text: "조건", options: { bold: true, color: WHITE, fill: { color: NAVY } } }, { text: "판 수", options: { bold: true, color: WHITE, fill: { color: NAVY } } }, { text: "성공", options: { bold: true, color: WHITE, fill: { color: NAVY } } }, { text: "메모", options: { bold: true, color: WHITE, fill: { color: NAVY } } }],
    ["맨손 (이전 실행)", `${bare.length + 7}`, "0", "시험 7판 + 도끼 지급 오류로 맨손이던 실행"],
    ["철도끼, 행동 9개", `${axe1.length + axe9.length}`, `${[...axe1, ...axe9].filter((r) => r.success).length}`, `약 1시간, PPO 업데이트 ${axe9upd.length}회: 하늘을 보는 행동이 많았음`],
    ["철도끼, 행동 6개 (현재)", `${eps.length}`, `${wins.length}`, `PPO 업데이트 ${upd.length}회, 목표 10만 스텝`],
  ];
  s.addTable(rows, { x: 0.6, y: 3.55, w: 12.13, colW: [2.8, 1.4, 1.4, 6.53], fontSize: 14, fontFace: FONT, color: INK, border: { type: "solid", pt: 0.75, color: "D9DEE7" }, rowH: 0.46, margin: 0.08 });
  card(s, 0.6, 5.55, 12.13, 1.1, TINT);
  const msg = wins.length
    ? `첫 성공은 ${wins[0].step.toLocaleString()}번째 행동 무렵, 지금까지 ${eps.length}판 중 ${wins.length}판 성공 (${Math.round((100 * wins.length) / eps.length)}%)`
    : "아직 원목 획득 없음: 성공해야만 점수를 주는 구조라 초반에는 배울 신호가 거의 없음 (희소 보상). 학습 초반 단계이며 본 학습은 계속 진행 중";
  text(s, msg, 0.85, 5.55, 11.6, 1.1, { fontSize: 15, valign: "middle" });
}

// 6 video
{
  const s = content("실제 플레이 영상", video ? vid[1] : "시험 학습 화면");
  const cover = "data:image/png;base64," + fs.readFileSync(FIG("pixel_episode_start_hud.png")).toString("base64");
  if (video) s.addMedia({ type: "video", path: video, cover, x: 0.6, y: 1.8, w: 7.6, h: 4.28 });
  else s.addImage({ path: FIG("pixel_random_mid.png"), x: 0.6, y: 1.8, w: 7.6, h: 4.28 });
  text(s, "슬라이드쇼에서 재생, 왼쪽 위 글씨는 녹화용 표시 (AI 입력 아님)", 0.6, 6.15, 7.6, 0.4, { fontSize: 12, color: MUTED });
  card(s, 8.6, 1.8, 4.13, 4.85);
  text(s, "보는 포인트", 8.85, 1.95, 3.7, 0.45, { fontSize: 18, bold: true, color: NAVY });
  bullets(s, [
    "가운데 + 표시가 조준점",
    "학습 초반이라 거의 무작위로 움직임",
    "공격을 이어 누르지 못하면 나무가 안 깨짐",
    "학습이 되면 나무를 향해 돌고 공격을 이어 눌러야 함",
  ], 8.85, 2.5, 3.7, 4.0, 15);
}

// 7 issues
{
  const s = content("지금까지 겪은 문제와 해결", "모두 실제 기록(캡처, 영상, 로그)으로 원인을 확인");
  const rows = [
    ["마우스 입력이 무시됨", "게임 메뉴가 열려 있었음 → 매 판 시작 전 회전 확인, 메뉴는 Esc로 닫음"],
    ["맨손으로 63판 0회 성공", "원목 하나에 15번 연속 공격 필요 → 도끼 지급 (커리큘럼)"],
    ["도끼가 손에 없었음", "다른 칸에 들어감 (영상으로 발견) → 든 칸에 지급, 매 판 확인"],
    ["도끼로 1시간 학습해도 0회", "영상에서 하늘만 보는 시간이 김 → 필요 없는 행동(위·아래 보기, 점프) 제거"],
  ];
  rows.forEach(([a, b], i) => {
    const y = 1.85 + i * 1.18;
    card(s, 0.6, y, 12.13, 1.0, i % 2 ? LIGHT : "FDEEE6");
    text(s, a, 0.85, y, 3.9, 1.0, { fontSize: 16, bold: true, color: NAVY, valign: "middle" });
    text(s, b, 4.8, y, 7.7, 1.0, { fontSize: 15, valign: "middle" });
  });
}

// 8 next: short-term plan
{
  const s = content("앞으로의 계획 (단기)", "나무 캐기를 확실히 성공시키는 것이 우선");
  const plan = [
    ["진행 중", BLUE, "본 학습", "철도끼 조건, 10만 스텝 (약 6.5시간)"],
    ["다음", NAVY, "평가", "학습된 AI vs 무작위 vs 계속 공격만, 처음 보는 시작 위치에서 각 30판"],
    ["다음", NAVY, "정리", "학습 곡선, 성공·실패 영상, 학습 전후 비교"],
    ["조건부", ORANGE, "성공률 20% 미만이면", "사람 플레이 30~60분 녹화 → 따라 배우기(BC) → PPO로 다듬기"],
  ];
  plan.forEach(([t, c, h, d], i) => {
    const y = 1.85 + i * 1.18;
    card(s, 0.6, y, 12.13, 1.0, i === 0 ? TINT : LIGHT);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 0.85, y: y + 0.32, w: 1.2, h: 0.36, fill: { color: c }, line: { color: c }, rectRadius: 0.06 });
    text(s, t, 0.85, y + 0.32, 1.2, 0.36, { fontSize: 12, bold: true, color: WHITE, align: "center", valign: "middle" });
    text(s, h, 2.3, y, 2.9, 1.0, { fontSize: 16, bold: true, color: NAVY, valign: "middle" });
    text(s, d, 5.2, y, 7.3, 1.0, { fontSize: 15, valign: "middle" });
  });
}

// 9 roadmap: long-term
{
  const s = content("앞으로의 계획 (장기): 엔더 드래곤까지", "단계마다 따로 학습·평가, 지금은 1단계 완료와 2단계 진행 중");
  const stages = [["실행·관찰", "완료", GREEN], ["눈앞 나무", "진행 중", BLUE], ["맨손·숲에서\n나무 찾기", "계획", GREY], ["도구 제작", "계획", GREY], ["철·밤 생존", "계획", GREY], ["네더", "계획", GREY], ["엔드 포털", "계획", GREY], ["드래곤", "계획", GREY]];
  stages.forEach(([t, st, col], i) => {
    const x = 0.6 + i * 1.52;
    card(s, x, 1.9, 1.4, 2.3, i < 2 ? TINT : LIGHT);
    s.addShape(pres.shapes.OVAL, { x: x + 0.45, y: 2.05, w: 0.5, h: 0.5, fill: { color: col }, line: { color: col } });
    text(s, String(i + 1), x + 0.45, 2.05, 0.5, 0.5, { fontSize: 15, bold: true, color: WHITE, align: "center", valign: "middle" });
    text(s, t, x + 0.05, 2.7, 1.3, 0.8, { fontSize: 14, bold: true, color: NAVY, align: "center", valign: "middle" });
    text(s, st, x + 0.05, 3.55, 1.3, 0.45, { fontSize: 13, bold: true, color: col, align: "center", valign: "middle" });
  });
  card(s, 0.6, 4.55, 5.9, 2.1);
  text(s, "방법 계획", 0.85, 4.7, 5.4, 0.45, { fontSize: 17, bold: true, color: NAVY });
  bullets(s, ["3단계: 사람 시연 + PPO, 처음 보는 나무 종류로도 평가", "4단계 이후: 기술별로 나눠 학습(계층형), 사전학습 모델(VPT) 검토"], 0.85, 5.2, 5.4, 1.4, 14);
  card(s, 6.83, 4.55, 5.9, 2.1, TINT);
  text(s, "현실적인 기대", 7.08, 4.7, 5.4, 0.45, { fontSize: 17, bold: true, color: NAVY });
  bullets(s, ["순수 강화학습으로 드래곤을 잡은 공개 사례는 찾지 못함", "이번 학기 목표: 2~3단계 (나무 캐기, 나무 찾기)"], 7.08, 5.2, 5.4, 1.4, 14);
}

const out = process.env.DECK_OUT || path.join(__dirname, "interim", "minecraft_interim.pptx");
fs.mkdirSync(path.dirname(out), { recursive: true });
pres.writeFile({ fileName: out }).then((f) => console.log("wrote", f));
