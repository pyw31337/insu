/*
 * COPYRIGHT (c) MERITZ Fire Insurance 2015
 * This software is the proprietary information of MERITZ Fire Insurance.
 * 
 * Modeler : 강환기
 *
 * Revision History
 * Author Date       Description
 * ------ ---------- ----------- 
 * 강환기 2015-08-12 First Draft
 */
// BotManager 브라우저 에이전트 (collectPath + /agent.js?v=jar버전) — jar 교체 시 v 값 같이 변경  
(function() {
	if (window.__bmAgentLoaded) return;
	window.__bmAgentLoaded = true;
	var cfg = window['BotManager-config'] || (window['BotManager-config'] = {});
	cfg.detectOnLoad = false;
	// devtools 탐지(debugger 루프·콘솔 초기화) — 개발계는 끄고, 그 외는 localStorage BM-devtools-off=Y 일 때만 끔
	var devOff = (window.mz && mz.ENVIRINFODIVCD == 'D');
	try { devOff = devOff || localStorage.getItem('BM-devtools-off') === 'Y'; } catch (e) {}
	if (devOff) cfg.detectDevTools = false;
	var s = document.createElement('script');
	s.src = '/bm-collect/agent.js?v=1.13.1';
	(document.head || document.getElementsByTagName('head')[0]).appendChild(s);
})();
(function(angular, mz) {
	
	const productPaths = [
		'/health-and-kids',
		'/auto-and-driver/all-lifecare',
		'/auto-and-driver/fire',
		'/auto-and-driver/auto/direct-auto',
		'/annuity-and-saving/annuity/for-the-aged',
		'/annuity-and-saving/saving/saving'
	];

	if (productPaths.some(path => window.location.pathname.startsWith(path))) {
		mz.load('default/app/comm/', [
			'config.js',
			'controller.js',
			'directive.js',
			'smartBanner.js',
			'fileUtil.js',
			'filter.js',
			'http.js',
			'lib.js',
			'menu.js',
			'paging.js',
			'provider.js',
			'search.js',
			'service.js',
			'util.js' ,
			'mzCbMgr.js',
			'chatMgr.js',
			'chatbot_pop.js',
			'analysis.js',
			'tm_service.js'
		],true); 
	}
	else {
		mz.load('default/app/comm/', [
		    'athdc.js',
			'config.js',
			'controller.js',
			'directive.js',
			'smartBanner.js',
			'fileUtil.js',
			'filter.js',
			'http.js',
			'lib.js',
			'menu.js',
			'oz.js',
			'paging.js',
			'provider.js',
			'search.js',
			'service.js',
			'util.js' ,
			'analysis.js',
			'naver.js',
			'kakaoauth.js',
			'finCert.js'
		],true); 
	}
	
})(angular, mz);
