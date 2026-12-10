/* 렛츠인슈 관리 화면 — 인증 없음.
 * 이 화면은 공개 읽기 전용 대시보드입니다. 서버가 없는 정적 사이트라 진짜 인증을
 * 제공할 수 없고, 그래서 비밀번호·해시·salt를 이 파일에 두지 않습니다.
 * 예전에는 기본 비밀번호 해시가 공개 코드에 있었고, 비밀번호를 바꿔도 기본값으로
 * 들어갈 수 있었습니다. 그 코드는 삭제했습니다. 새 인증 방식을 지어내지 않습니다.
 * 아래 LPAuth는 admin.js가 참조하던 이름만 남긴 하위 호환 껍데기입니다.
 * isLoggedIn()이 항상 true인 것은 "로그인했다"는 뜻이 아니라, 이 화면에
 * 로그인이라는 개념 자체가 없다는 뜻입니다.
 */
(function () {
  "use strict";
  window.LPAuth = {
    supported: true,
    isLoggedIn: function () { return true; },
    logout: function () {},
    isCustom: function () { return false; },
    waitSeconds: function () { return 0; },
    login: async function () { return { ok: true }; },
    change: async function () { return { ok: false, reason: "비밀번호 변경은 제공하지 않습니다. 이 화면은 공개 읽기 전용 대시보드입니다." }; },
    resetLocal: function () {}
  };
})();
