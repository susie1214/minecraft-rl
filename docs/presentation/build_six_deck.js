// Six-slide, three-minute deck: "Can a Minecraft agent kill the dragon, and how much did reinforcement learning help?"
// Every number is copied from a log or result file named next to it; A_* constants are the survival-world status
// at the time of the build (update them, then: tools/node/node.exe build_six_deck.js).
// Output: minecraft_rl_six.pptx (+ notes = the Korean speaker script). Env: DECK_OUT
const fs = require("fs");
const path = require("path");
const pptxgen = require("pptxgenjs");

const ROOT = path.join(__dirname, "..", "..");
const R = (...p) => path.join(ROOT, "results", ...p);

// survival world (start condition A), from runs/progress/dragon217.log and stall217.log
const A_TIME = process.env.A_TIME || "12-18 12:20";
const A_STATE = process.env.A_STATE || "네더 · 블레이즈 막대 7 · 엔더 진주 6/11";
const A_STAGE = Number(process.env.A_STAGE || 2);   // 0 나무, 1 네더, 2 요새·재료, 3 엔드, 4 드래곤

const NAVY = "1E2761", BLUE = "257DE0", ORANGE = "F47230", GREEN = "00A37A", RED = "D64545", GREY = "8A93A6";
const INK = "1F2430", MUTED = "5B6170", LIGHT = "F3F5F9", LINE = "D9DEE7", WHITE = "FFFFFF";
const FONT = "Malgun Gothic";

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";
pres.theme = { headFontFace: FONT, bodyFontFace: FONT };
pres.title = "마인크래프트 에이전트는 드래곤을 잡았을까";

pres.defineSlideMaster({
  title: "Q",
  background: { color: WHITE },
  objects: [
    { rect: { x: 0, y: 0, w: 13.33, h: 0.12, fill: { color: NAVY } } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.4, w: 12.1, h: 0.75, fontSize: 32, bold: true,
      color: NAVY, fontFace: FONT, margin: 0, valign: "middle" }, text: "" } },
    { placeholder: { options: { name: "msg", type: "body", x: 0.6, y: 1.15, w: 12.1, h: 0.55, fontSize: 18, color: BLUE,
      fontFace: FONT, margin: 0, valign: "middle" }, text: "" } },
  ],
  slideNumber: { x: 12.2, y: 7.0, w: 0.55, h: 0.3, fontSize: 10, color: MUTED, fontFace: FONT, align: "right" },
});

function slide(title, msg, notes) {
  const s = pres.addSlide({ masterName: "Q" });
  s.addText(title, { placeholder: "title" });
  s.addText(msg, { placeholder: "msg" });
  s.addNotes(notes);
  return s;
}
const txt = (s, t, o) => s.addText(t, { margin: 0, isTextBox: true, fontFace: FONT, color: INK, ...o });
const cap = (s, t, x, y, w) => txt(s, t, { x, y, w, h: 0.3, fontSize: 11, color: MUTED });
function box(s, x, y, w, h, fill, line) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, fill: { color: fill }, line: { color: line || fill }, rectRadius: 0.08 });
}
function img(s, file, x, y, w, c) {
  const h = w * 480 / 854;
  s.addImage({ path: file, x, y, w, h });
  if (c) cap(s, c, x, y + h + 0.05, w);
  return h;
}
function arrow(s, x1, y1, x2, y2, color = GREY) {
  s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, line: { color, width: 2.5, endArrowType: "triangle" } });
}
const SCRIPT = [];

// 1 -------------------------------------------------------------------------------------------------
{
  const notes = "저는 마인크래프트 게임 화면을 보고 키보드와 마우스로 움직이는 AI를 만들었어요. " +
    "처음 목표는 나무 한 그루를 캐는 것이었고, 마지막 목표는 엔더 드래곤을 잡는 것이었어요. " +
    `지금까지 드래곤 전투만 따로 준비한 세이브에서는 드래곤을 한 번 잡았고, 처음부터 하는 생존 월드는 ${A_STATE}까지 왔어요.`;
  const s = slide("무엇에 도전했나요?", "게임 화면만 보고 나무 한 개 캐기에서 시작해, 엔더 드래곤을 목표로 삼았습니다", notes);
  img(s, R("figures", "stage1_game_view.png"), 0.6, 2.0, 5.6, "출발점: 나무 앞에서 원목 한 개 캐기");
  arrow(s, 6.4, 3.6, 7.0, 3.6, NAVY);
  s.addMedia({ type: "video", path: R("endB", "B5d_kill_clip.mp4"), cover: "data:image/png;base64," + fs.readFileSync(R("endB", "B5d_kill_frame_121835.png")).toString("base64"),
    x: 7.15, y: 2.0, w: 5.6, h: 5.6 * 480 / 854 });
  cap(s, "도착점: 드래곤 처치 영상 28초 (12-18 12:18, 전투 전용 세이브, 클릭하면 재생)", 7.15, 2.0 + 5.6 * 480 / 854 + 0.05, 5.6);
  box(s, 0.6, 5.55, 12.15, 1.2, "F3F5F9");
  txt(s, [
    { text: "최신 실제 도달 지점", options: { bold: true, color: NAVY, breakLine: true } },
    { text: `전투 전용 세이브(장비 지급): 드래곤 처치 1회   |   생존 월드 이어하기: ${A_STATE} (${A_TIME} 기준)`, options: {} },
  ], { x: 0.85, y: 5.65, w: 11.7, h: 1.0, fontSize: 16, valign: "middle" });
  SCRIPT.push(["1. 무엇에 도전했나요?", notes]);
}

// 2 -------------------------------------------------------------------------------------------------
{
  const notes = "AI는 여러 번 해 보고, 예상보다 잘된 행동을 다음에 조금 더 자주 고르도록 연습했어요. " +
    "이렇게 고르는 방법을 조금씩 바꾸는 게 PPO예요. " +
    "AI가 본 것은 작게 줄인 게임 화면 네 장이고, 고를 수 있는 행동은 여섯 가지였어요.";
  const s = slide("AI는 어떻게 배웠나요?", "해 보고 → 점수를 받고 → 잘된 행동을 조금 더 자주 고르기 (PPO)", notes);
  const steps = [["실제 화면", "84×84 화면 4장"], ["키 누르기", "행동 6가지 중 하나"], ["원목 획득", "게임 안에서 일어난 일"],
    ["점수", "원목 +1"], ["다시 시도", "10만 번 반복"]];
  steps.forEach(([a, b], i) => {
    const x = 0.6 + i * 2.5;
    box(s, x, 2.3, 2.05, 1.5, i === 3 ? "FFF1E8" : "E8F0FC", i === 3 ? ORANGE : BLUE);
    txt(s, a, { x, y: 2.45, w: 2.05, h: 0.55, fontSize: 20, bold: true, align: "center", color: NAVY });
    txt(s, b, { x, y: 3.05, w: 2.05, h: 0.5, fontSize: 13, align: "center", color: MUTED });
    if (i < 4) arrow(s, x + 2.1, 3.05, x + 2.45, 3.05, NAVY);
  });
  s.addShape(pres.shapes.LINE, { x: 1.6, y: 3.95, w: 10.0, h: 0, line: { color: GREY, width: 2.5, beginArrowType: "triangle" } });
  s.addImage({ path: R("figures", "policy_input_4frames.png"), x: 0.6, y: 4.35, w: 6.2, h: 2.3, sizing: { type: "contain", w: 6.2, h: 2.3 } });
  cap(s, "AI가 실제로 본 입력: 연속된 화면 4장", 0.6, 6.68, 6.2);
  box(s, 7.2, 4.35, 5.55, 2.3, "F3F5F9");
  txt(s, [
    { text: "PPO 한 줄 설명", options: { bold: true, color: NAVY, breakLine: true } },
    { text: "예상보다 점수가 좋았던 행동은 고를 확률을 올리고, 나빴던 행동은 내립니다. ", options: {} },
    { text: "한 번에 너무 크게 바꾸지 않도록 새 정책과 옛 정책의 확률 비율을 목표식에서 잘라(clip) 다룹니다.", options: {} },
  ], { x: 7.45, y: 4.5, w: 5.1, h: 2.0, fontSize: 15, valign: "top" });
  SCRIPT.push(["2. AI는 어떻게 배웠나요?", notes]);
}

// 3 -------------------------------------------------------------------------------------------------
{
  const notes = "같은 조건으로 서른 판씩 시켜 봤어요. 아무렇게나 누르면 0판, 계속 때리기만 하면 3판 성공했어요. " +
    "연습한 AI는 30판을 모두 성공했고, 평균 9.3번 만에 원목을 얻었어요. 모든 판은 화면에 나무가 보이는 곳에서 시작했어요.";
  const s = slide("연습하니 얼마나 좋아졌나요?", "같은 조건 30판: 연습한 AI 30판 성공, 무작위 0판, 공격만 3판", notes);
  s.addChart(pres.charts.BAR, [{ name: "성공 판 수", labels: ["무작위", "공격만", "연습한 AI (PPO)"], values: [0, 3, 30] }], {
    x: 0.8, y: 1.9, w: 7.4, h: 4.9, barDir: "col", chartColors: [GREY, GREY, BLUE], valAxisMaxVal: 35, valAxisMinVal: 0,
    valAxisMajorUnit: 10, showValue: true, dataLabelPosition: "outEnd", dataLabelFontSize: 18, dataLabelFontFace: FONT,
    catAxisLabelFontFace: FONT, catAxisLabelFontSize: 15, valAxisLabelFontFace: FONT, valGridLine: { color: "E6E9EF", size: 0.5 },
    catGridLine: { style: "none" }, showLegend: false, varyColors: true,
  });
  box(s, 8.6, 2.0, 4.15, 4.7, "F3F5F9");
  txt(s, [
    { text: "평가 조건", options: { bold: true, color: NAVY, breakLine: true } },
    { text: "새 시작 위치 30곳, 화면에 나무가 보이는 곳에서 시작", options: { bullet: true, breakLine: true } },
    { text: "입력: 84×84 화면 4장, 행동 6가지", options: { bullet: true, breakLine: true } },
    { text: "기본 PPO 10만 스텝", options: { bullet: true, breakLine: true } },
    { text: "성공까지 평균 9.3행동", options: { bullet: true, breakLine: true } },
    { text: "주의: 나무 캐기 결과이며 드래곤 전투 성공률이 아님", options: { bullet: true, color: RED } },
  ], { x: 8.85, y: 2.15, w: 3.7, h: 4.4, fontSize: 15, valign: "top", paraSpaceAfter: 6 });
  SCRIPT.push(["3. 연습하니 얼마나 좋아졌나요?", notes]);
}

// 4 -------------------------------------------------------------------------------------------------
function hpSeries(files) {
  const pts = [];
  let t0 = null;
  for (const f of files) {
    const rows = fs.readFileSync(R("endB", f), "utf8").trim().split(/\r?\n/).slice(1);
    for (const r of rows) {
      const [t, hp] = r.split(",");
      if (hp === "none" || hp === "err" || hp === undefined) continue;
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
    labels.push(m.toFixed(0));
    vals.push(near.length ? Math.round(near.reduce((a, p) => a + p[1], 0) / near.length) : null);
  }
  return { labels, vals };
}
{
  const notes = "가장 어려웠던 건 드래곤의 체력이 다시 차는 문제였어요. 철창 안에 든 수정 두 개를 화살로 못 맞혀서, " +
    "드래곤이 날아다니는 동안 체력을 200까지 다시 채웠어요. 그래서 블록을 쌓아 올라가 철창을 깨고, 멀리 내려와 화살로 맞히게 고쳤더니 " +
    "체력이 다시 차지 않았고 드래곤을 잡을 수 있었어요.";
  const s = slide("무엇이 어려웠나요?", "철창 속 수정 2개가 드래곤을 계속 회복시켰습니다 → 철창을 깨고 제거", notes);
  const fail = bucket(hpSeries(["endB_B3_hp.csv"]), 0.5, 8);
  const win = bucket(hpSeries(["endB_B5d_hp.csv", "endB_B5d_cont_hp.csv"]), 0.5, 8);
  s.addChart(pres.charts.LINE, [
    { name: "B3 (철창 수정 2개 남음)", labels: fail.labels, values: fail.vals },
    { name: "B5d (수정 10개 모두 제거)", labels: win.labels, values: win.vals },
  ], {
    x: 0.6, y: 1.85, w: 7.3, h: 4.75, chartColors: [RED, GREEN], lineSize: 3, lineDataSymbol: "none",
    valAxisMinVal: 0, valAxisMaxVal: 200, valAxisMajorUnit: 50, showLegend: true, legendPos: "b", legendFontFace: FONT,
    legendFontSize: 13, catAxisLabelFontFace: FONT, valAxisLabelFontFace: FONT, catAxisTitle: "전투 시작 후 시간(분)",
    showCatAxisTitle: true, catAxisTitleFontSize: 12, valAxisTitle: "드래곤 체력", showValAxisTitle: true, valAxisTitleFontSize: 12,
    catAxisLabelFrequency: 2, valGridLine: { color: "E6E9EF", size: 0.5 }, catGridLine: { style: "none" },
  });
  cap(s, "출처: 1초 간격 체력 기록 results/endB/endB_*_hp.csv (서버 조회, 채점 전용). B5d는 판정 오류로 한 번 재시작해 이어 붙임", 0.6, 6.65, 7.3);
  img(s, R("endB", "B3_melee_hit_frame.png"), 8.2, 1.9, 4.55, "B3: 착지한 드래곤을 쳐서 붉게 깜빡임 (피해 확인)");
  box(s, 8.2, 4.75, 4.55, 1.95, "F3F5F9");
  txt(s, [
    { text: "관찰한 사실: ", options: { bold: true, color: NAVY } },
    { text: "B3는 착지 때 200→162까지 깎았지만 40초 뒤 189로 회복", options: { breakLine: true } },
    { text: "추측: ", options: { bold: true, color: ORANGE } },
    { text: "회복원은 철창 수정 2개 (회복 범위 32블록 안을 날 때)", options: { breakLine: true } },
    { text: "수정 후: ", options: { bold: true, color: GREEN } },
    { text: "철창 제거 1회 97초, 그 뒤 회복 없이 처치", options: {} },
  ], { x: 8.4, y: 4.85, w: 4.2, h: 1.8, fontSize: 13, valign: "top", paraSpaceAfter: 4 });
  SCRIPT.push(["4. 무엇이 어려웠나요?", notes]);
}

// 5 -------------------------------------------------------------------------------------------------
{
  const notes = "나무 캐기는 AI가 연습으로 배운 조작으로 했어요. 하지만 드래곤 전투는 제가 미리 적어 둔 조작이 모든 행동을 골랐고, " +
    "연습으로 배운 조작은 아직 쓰지 않았어요. 게임 안에서 사람이 대신 움직인 적은 없지만, 시도 사이에 코드를 고친 건 사람이에요. " +
    "다음에는 블레이즈 막대 줍기부터 연습으로 배운 조작으로 바꿔서, 미리 적어 둔 조작과 똑같은 시험으로 비교할 거예요.";
  const s = slide("이번에는 AI가 어디까지 직접 했나요?", "나무는 연습으로 배운 조작, 드래곤 전투는 아직 미리 적어 둔 조작", notes);
  const H = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY } } });
  s.addTable([
    [H("과제"), H("누가 조종했나"), H("성공"), H("스크립트 조종 비율"), H("사람 도움")],
    ["나무 한 개 캐기", "연습으로 배운 조작 (PPO)", "30/30", "0%", "0회"],
    ["드래곤 전투 (전투 전용 세이브)", "미리 적어 둔 조작", "1회 처치 / 전투 시도 5회", "100% (근접 37, 대기 236)", "게임 안 0회 · 시도 사이 코드 수정 (기록표)"],
    ["생존 월드 이어하기", "미리 적어 둔 조작 + 서버 정보", "진행 중", "100%", "이동 보조 1회 허용"],
    ["블레이즈 막대 줍기 (BC → PPO)", "연습으로 배운 조작", "평가 전", "평가 전", "평가 전"],
  ], { x: 0.6, y: 1.9, w: 12.15, colW: [2.9, 2.75, 2.2, 2.3, 2.0], fontSize: 13, fontFace: FONT, color: INK,
    border: { type: "solid", pt: 0.75, color: LINE }, margin: 0.07 });
  const flow = ["다음 할 일을 고른다", "연습한 기술로 움직인다", "실패한 이유를 기억하고 다시 고른다"];
  flow.forEach((t, i) => {
    const x = 0.6 + i * 4.15;
    box(s, x, 5.0, 3.6, 0.9, "E8F0FC", BLUE);
    txt(s, t, { x, y: 5.0, w: 3.6, h: 0.9, fontSize: 15, bold: true, align: "center", valign: "middle", color: NAVY });
    if (i < 2) arrow(s, x + 3.65, 5.45, x + 4.1, 5.45, NAVY);
  });
  txt(s, "설계 단계(자동화 전). 실제 사례 하나: B3 실패 원인 \"철창 수정이 회복시킴\"을 기록 → 다음 시도에서 철창 제거 기술을 먼저 고름 → B5d 처치. 이번에는 사람이 이 순환을 돌렸음",
    { x: 0.6, y: 6.05, w: 12.15, h: 0.7, fontSize: 13, color: MUTED });
  SCRIPT.push(["5. 이번에는 AI가 어디까지 직접 했나요?", notes]);
}

// 6 -------------------------------------------------------------------------------------------------
{
  const first = "전투 직전 복제 세이브(장비 지급)에서 5번째 전투 시도에, 미리 적어 둔 조작이 잡았습니다.";
  const notes = first + " 생존 월드 처음부터는 아직 못 잡았고, " + `${A_STATE}까지 왔어요. ` +
    "다음에 검증할 기술 하나는 엔더 진주 모으기예요. 엔더맨을 지붕 아래로 유인해 잡는 방법이 실제로 빨라지는지 확인할 거예요.";
  const s = slide("드래곤은 잡았나요?", first, notes);
  const stages = ["나무", "네더", "요새·재료", "엔드", "드래곤"];
  stages.forEach((t, i) => {
    const x = 0.9 + i * 2.55;
    const doneA = i <= A_STAGE;
    s.addShape(pres.shapes.OVAL, { x, y: 2.55, w: 1.2, h: 1.2, fill: { color: doneA ? BLUE : "E6E9EF" }, line: { color: doneA ? BLUE : GREY } });
    txt(s, t, { x: x - 0.4, y: 3.85, w: 2.0, h: 0.45, fontSize: 17, bold: true, align: "center", color: NAVY });
    if (i < 4) s.addShape(pres.shapes.LINE, { x: x + 1.2, y: 3.15, w: 1.35, h: 0, line: { color: GREY, width: 3 } });
  });
  txt(s, "생존 월드 (A) 도달", { x: 0.9 + A_STAGE * 2.55 - 0.6, y: 2.05, w: 2.4, h: 0.4, fontSize: 13, bold: true, color: BLUE, align: "center" });
  s.addShape(pres.shapes.OVAL, { x: 0.9 + 4 * 2.55 + 0.25, y: 2.8, w: 0.7, h: 0.7, fill: { color: GREEN }, line: { color: GREEN } });
  txt(s, "전투 세이브 (B) 처치", { x: 0.9 + 4 * 2.55 - 0.6, y: 4.3, w: 2.4, h: 0.4, fontSize: 13, bold: true, color: GREEN, align: "center" });
  const H = (t) => ({ text: t, options: { bold: true, color: WHITE, fill: { color: NAVY } } });
  s.addTable([
    [H("시작 조건"), H("결과"), H("시도"), H("조종")],
    ["B 엔드 전투 직전 복제 세이브, 장비 지급", "처치 (12-18 12:18:35)", "전투 5회 중 1회 성공", "미리 적어 둔 조작 100%"],
    ["A 생존 월드 이어하기 (run 151~)", A_STATE + ` (${A_TIME})`, "run 217 진행 중", "미리 적어 둔 조작 + 서버 정보"],
    ["새 월드 무개입 완주", "평가 전", "0", "-"],
  ], { x: 0.6, y: 4.95, w: 12.15, colW: [3.9, 3.35, 2.3, 2.6], fontSize: 13, fontFace: FONT, color: INK,
    border: { type: "solid", pt: 0.75, color: LINE }, margin: 0.07 });
  SCRIPT.push(["6. 드래곤은 잡았나요?", notes]);
}

const out = process.env.DECK_OUT || path.join(__dirname, "minecraft_rl_six.pptx");
pres.writeFile({ fileName: out }).then(() => {
  const txtOut = out.replace(/\.pptx$/, "_script.txt");
  fs.writeFileSync(txtOut, "﻿" + SCRIPT.map(([t, n]) => `${t}\n${n}\n`).join("\n"), "utf8");
  console.log("wrote", out, "and", txtOut);
});
