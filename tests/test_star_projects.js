const assert = require("node:assert/strict");
const profileStore = require("../docs/profile-store-v2.js");
const workspace = require("../docs/application-workspace.js");

const memory = new Map();
const storage = {
  getItem: (key) => memory.get(key) ?? null,
  setItem: (key, value) => memory.set(key, value),
  removeItem: (key) => memory.delete(key),
};

// Existing v2 data must load without moving, splitting, or replacing the user's prose.
const existing = {
  id: "old-project", type: "프로젝트", title: "기존 프로젝트",
  role: "실험 담당", situation: "기존 배경과 목표", action: "기존 실행 내용",
  result: "기존 관찰 결과", rawNotes: "아직 정리하지 않은 원문",
  tools: "SEM", verifiedNumbers: "조건 3종", confirmedRecall: "본인 확인 기록",
};
memory.set(profileStore.STORAGE_KEY, JSON.stringify({ experiences: [existing] }));
const loaded = profileStore.load(storage);
for (const [key, value] of Object.entries(existing)) {
  assert.equal(loaded.experiences[0][key], value, `Existing ${key} must be preserved`);
}
assert.equal(loaded.experiences[0].task, "");
assert.match(workspace.buildResumeText(loaded), /기존 배경과 목표[\s\S]*기존 실행 내용[\s\S]*기존 관찰 결과/);

const star = {
  id: "star-project", type: "프로젝트", title: "조건 비교 실험", status: "진행 중",
  role: "측정 담당", situation: "샘플별 형상 차이가 발생함",
  task: "세 조건의 형상 차이를 비교해 원인 후보를 좁히기",
  action: "측정 결과를 비교하고 팀원과 실험 기록을 공유함",
  result: "조건별 차이를 관찰하고 추가 확인 항목을 정리함",
  evidence: "실험노트와 관찰 이미지\nhttps://example.org/project-notes",
  nextAction: "추후패키징실험 수행", dueDate: "2030.02.01",
};
profileStore.save({ experiences: [existing, star] }, storage);
// The same normalized payload is used for JSON backup and import.
const backup = JSON.parse(JSON.stringify({ version: 2, profile: profileStore.load(storage) }));
profileStore.save(backup.profile, storage);
const restored = profileStore.load(storage);
assert.equal(restored.experiences.length, 2);
for (const [key, value] of Object.entries(star)) {
  assert.equal(restored.experiences[1][key], value, `STAR ${key} must survive save and backup`);
}

const evidence = profileStore.toEvidenceEntries(restored).find((entry) => entry.id === star.id);
assert.match(evidence.text, /목표·맡은 과제 세 조건의 형상 차이를 비교해 원인 후보를 좁히기/);
assert.match(evidence.text, /진행 상태 진행 중/);
assert.doesNotMatch(evidence.text, /추후패키징실험|2030\.02\.01|example\.org/);
assert.doesNotMatch(profileStore.toExperienceText(restored), /추후패키징실험|2030\.02\.01/);

const resume = workspace.buildResumeText(restored);
assert.match(resume, /S · 상황·문제: 샘플별 형상 차이가 발생함/);
assert.match(resume, /T · 목표·맡은 과제: 세 조건의 형상 차이를 비교해 원인 후보를 좁히기/);
assert.match(resume, /A · 직접 행동: 측정 결과를 비교/);
assert.match(resume, /R · 결과·배운 점: 조건별 차이를 관찰/);
assert.match(resume, /근거 자료: 실험노트와 관찰 이미지/);
assert.doesNotMatch(resume, /추후패키징실험|2030\.02\.01|undefined/);

const taskOnly = profileStore.normalize({ experiences: [{ task: "담당 과제만 먼저 기록" }] });
assert.equal(taskOnly.experiences.length, 1);
assert.match(profileStore.toExperienceText(taskOnly), /담당 과제만 먼저 기록/);
assert.doesNotMatch(profileStore.toExperienceText({ experiences: [{
  task: "현재 과제", rawNotes: "구조화 이전 초안",
}] }), /구조화 이전 초안/);
assert.deepEqual(workspace.buildResumeSections({ experiences: [{ nextAction: "나중 할 일" }] }), []);

console.log("STAR project storage, compatibility, and resume tests passed");
