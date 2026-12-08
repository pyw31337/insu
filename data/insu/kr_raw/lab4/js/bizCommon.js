/**
 * 업무공통 함수 정의
 *  - as-is소스 /HOMEB2C/docs/js/common/common.js에서 이관
 * @alias 업무공통 함수 정의
 * @date 2021.07.06
 * @author
 * @param
 * @return
 * @example
 */


/**
 * <b>[AS-IS]</b>해당함수는 사용 필요시 업무확인 후 AS-IS라벨 삭제된 상태로 사용할것. 최종적으로 AS-IS 라벨 제거되지 않은 함수는 삭제예정.<br/>
 * 금액을 콤마(,)가 포함된 포맷으로 변환한다.
 *
 * @deprecated <font color="red">getCommaNum() 함수로 변경</font>
 * @author as-is
 * @param {Number} n - 변환전 금액
 */
/*
function getCurrencyValue(n){
	n = parseFloat(n);
	var reg = /(^[+-]?\d+)(\d{3})/; // 정규식
	n += ''; // 숫자를 문자열로 변환

	while (reg.test(n))
		n = n.replace(reg, '$1' + ',' + '$2');

	return n;
}
*/

/**
 * 공통 은행목록 배열 변수
 *
 * @author as-is
 * @ignore
 * @array ["업무타입(A/B/C)", "은행코드", "은행명"]
 * @업무타입
 *       2021/10/21 G 타입 삭제, B타입 사용할 것. A타입 삭제 C타입 사용할 것
 *       A : 승용차요일제 OBD 관리화면 에코마일리지 OBD 관리화면 자동차 신규(원스탑)/갱신 가입설계 시 에코마일리지 담보 선택
 *       시 자동차 에코마일리지 중도가입 시 인터넷창구 > 납입/환급/해지 > 보험료납입_자동차갱신_3or4단계_환급계좌
 *       B : 휴면보험금 자동이체 신청/변경 태아확정(자녀등록) - 환급시 청약철회 운전자범위/연령특약변경 시 환급
 *       C : 즉시이체   태아확정(자녀등록) - 추징시
 *       D : 보험계약대출 상환
 *       E : 보험계약대출 신청
 *       F : 인터넷창구 > 납입/환급/해지 > 보험료납입_장기_2단계_납입계좌 입력 운전자범위/연령특약변경 시 즉시이체 업무
 *       (원래 C 타입이었는데 현업요청으로 [산업은행, 수협, 새마을금고, 신용협동조합, 상호저축은행] 제외)
 *       G : 사고접수화면 : 보상조회/청구 > 보험금청구 (원래 B 타입    K뱅크 추가되면서 G로 신규생성 - 20170410)  추가코드 : "089", "케이뱅크" "090", "카카오뱅크"
 *       H : 가상계좌 조회/부여 (가상계좌 부여가능 은행 10개만 해당되서 신규생성 - 20200327)
 */
var bankArr = new Array(
		["B", "004", "국민은행"],
		["B", "088", "신한은행"],
		["B", "020", "우리은행"],
		["B", "011", "농협은행"],
		["B", "012", "지역농협"],
		["B", "003", "기업은행"],
		["B", "081", "하나은행"],				//2020.02.03 은행명변경
		["B", "005", "하나은행(구.외환은행)"],	//2020.02.03 은행명변경
		["B", "027", "씨티은행"],
		["B", "023", "SC제일은행"],
		["B", "002", "산업은행"],
		["B", "039", "경남은행"],
		["B", "034", "광주은행"],
		["B", "031", "아이엠뱅크"],
		["B", "032", "부산은행"],
		["B", "037", "전북은행"],
		["B", "035", "제주은행"],
		["B", "071", "우체국"],
		["B", "007", "수협"],
		["B", "045", "새마을금고"],
		["B", "048", "신용협동조합"],
		["B", "050", "상호저축은행"],
		["B", "064", "산림조합중앙회"],
		["B", "054", "HSBC"],
		["B", "055", "도이치"],
		["B", "057", "JP모건"],
		["B", "261", "교보증권"],
		["B", "267", "대신증권"],
		["B", "238", "미래에셋증권"],		//2021.03.25 사명변경
		["B", "279", "동부증권"],
		["B", "209", "유안타증권"],
		["B", "287", "메리츠증권"],
		//["B", "230", "미래에셋증권"],		//2021.03.25 사명변경
		["B", "290", "부국증권"],
		["B", "240", "삼성증권"],
		["B", "268", "솔로몬투자증권"],
		["B", "291", "신영증권"],
		["B", "278", "신한금융투자"],
		//["B", "247", "우리투자증권"],
		["B", "247", "NH투자증권"],
		["B", "280", "유진투자증권"],
		["B", "265", "이트레이드증권"],
		["B", "264", "키움증권"],
		["B", "270", "하나대투증권"],
		["B", "262", "하이투자증권"],
		["B", "243", "한국투자증권"],
		["B", "269", "한화증권"],
		["B", "218", "KB증권(구현대)"],
		["B", "263", "HMC투자증권"],
		// ["B", "292", "케이프투자증권"],  // 2024.08.12 제외
		//["B", "289", "NH농협증권"],
		["B", "289", "NH투자증권(구농협)"],
		["B", "266", "SK증권"],
		["B", "089", "케이뱅크"],
		["B", "090", "카카오뱅크"],
		["B", "092", "토스뱅크"],
		["B", "294", "한국포스증권"],
		["C", "004", "국민은행"],
		["C", "088", "신한은행"],
		["C", "020", "우리은행"],
		["C", "011", "농협은행"],
		["C", "012", "지역농협"],
		["C", "003", "기업은행"],
		["C", "081", "하나은행"],
		["C", "005", "하나은행(구.외환은행)"],
		["C", "027", "씨티은행"],
		["C", "023", "SC제일은행"],
		["C", "002", "산업은행"],
		["C", "039", "경남은행"],
		["C", "034", "광주은행"],
		["C", "031", "아이엠뱅크"],
		["C", "032", "부산은행"],
		["C", "037", "전북은행"],
		["C", "035", "제주은행"],
		["C", "071", "우체국"],
		["C", "007", "수협"],
		["C", "045", "새마을금고"],
		["C", "048", "신용협동조합"],
		["C", "050", "상호저축은행"],
		["C", "089", "케이뱅크"],
		["C", "090", "카카오뱅크"],
		["D", "004", "국민은행"],
		["D", "088", "신한은행"],
		["D", "020", "우리은행"],
		["D", "011", "농협은행"],
		["D", "012", "지역농협"],
		["D", "003", "기업은행"],
		["D", "081", "하나은행"],				//2020.02.03 은행명변경
		["D", "005", "하나은행(구.외환은행)"],	//2020.02.03 은행명변경
		["D", "027", "씨티은행"],
		["D", "023", "SC제일은행"], 	//2015.10.20 은행명변경
		//["D", "002", "산업은행"], 2013.09.06 삭제.
		["D", "039", "경남은행"],
		["D", "034", "광주은행"],
		["D", "031", "아이엠뱅크"],
		["D", "032", "부산은행"],
		["D", "037", "전북은행"],
		["D", "035", "제주은행"],
		["D", "071", "우체국"],
		["D", "007", "수협"],
		["D", "045", "새마을금고"],
		["D", "048", "신용협동조합"],
		["D", "064", "산림조합중앙회"],	// 2022.12 추가	// 2025.04 삭제(지역농협(012)과 통합 즉시이체불가
		["D", "089", "케이뱅크"],
		["D", "090", "카카오뱅크"],
		["D", "092", "토스뱅크"],
		["E", "004", "국민은행"],
		["E", "088", "신한은행"],
		["E", "020", "우리은행"],
		["E", "011", "농협은행"],
		["E", "012", "지역농협"],
		["E", "003", "기업은행"],
		["E", "081", "하나은행"],				//2020.02.03 은행명변경
		["E", "005", "하나은행(구.외환은행)"],	//2020.02.03 은행명변경
		["E", "027", "씨티은행"],
		["E", "023", "SC제일은행"], 				//2015.10.20 은행명변경
		["E", "002", "산업은행"],
		["E", "039", "경남은행"],
		["E", "034", "광주은행"],
		["E", "031", "아이엠뱅크"],
		["E", "032", "부산은행"],
		["E", "037", "전북은행"],
		["E", "035", "제주은행"],
		["E", "071", "우체국"],
		["E", "007", "수협"],
		["E", "045", "새마을금고"],
		["E", "048", "신용협동조합"],
		["E", "050", "상호저축은행"],
		["E", "064", "산림조합중앙회"],	// 2022.12 추가
		["E", "209", "유안타증권"],
		["E", "218", "KB증권(구현대)"],
		//["E", "230", "미래에셋증권"],			//2021.03.25 사명변경
		["E", "238", "미래에셋증권"],			//2021.03.25 사명변경
		["E", "240", "삼성증권"],
		["E", "243", "한국투자증권"],
		["E", "247", "NH투자증권"],
		["E", "262", "하이투자증권"],
		["E", "263", "HMC투자증권"],
		["E", "265", "이트레이드증권"],
		["E", "266", "SK증권"],
		["E", "267", "대신증권"],
		["E", "270", "하나대투증권"],
		["E", "278", "굿모닝신한증권"],
		["E", "287", "메리츠증권"],
		["E", "089", "케이뱅크"],
		["E", "090", "카카오뱅크"],
		["E", "092", "토스뱅크"],
		["F", "004", "국민은행"],
		["F", "088", "신한은행"],
		["F", "020", "우리은행"],
		["F", "011", "농협은행"],
		["F", "012", "지역농협"],
		["F", "003", "기업은행"],
		["F", "081", "하나은행"],				//2020.02.03 은행명변경
		["F", "005", "하나은행(구.외환은행)"],	//2020.02.03 은행명변경
		["F", "027", "씨티은행"],
		["F", "023", "SC제일은행"],
		["F", "039", "경남은행"],
		["F", "034", "광주은행"],
		["F", "031", "아이엠뱅크"],
		["F", "032", "부산은행"],
		["F", "037", "전북은행"],
		["F", "035", "제주은행"],
		["F", "071", "우체국"],
		["F", "007", "수협"],
		["F", "045", "새마을금고"],
		["F", "048", "신용협동조합"],
		["F", "089", "케이뱅크"],
		["F", "090", "카카오뱅크"],
		["F", "092", "토스뱅크"],
		
		// [G] 사고접수화면 : 보상조회/청구 > 보험금청구
		["G", "004", "국민은행"],
		["G", "003", "기업은행"],
		["G", "011", "농협은행"],
		["G", "012", "지역농협"],
		["G", "088", "신한은행"],
		["G", "002", "산업은행"],
		["G", "020", "우리은행"],
		["G", "027", "한국씨티은행"],
		["G", "081", "하나은행"],
		["G", "005", "하나은행(구.외환은행)"],
		["G", "023", "SC제일은행"],
		["G", "039", "경남은행"],
		["G", "034", "광주은행"],
		["G", "031", "아이엠뱅크"],
		["G", "055", "도이치은행"],
		["G", "032", "부산은행"],
		["G", "064", "산림조합중앙회"],
		["G", "045", "새마을금고"],
		["G", "007", "수협은행"],
		["G", "048", "신협중앙회"],
		["G", "071", "우체국"],
		["G", "050", "저축은행"],
		["G", "037", "전북은행"],
		["G", "035", "제주은행"],
		["G", "090", "카카오뱅크"],
		["G", "089", "케이뱅크"],
		["G", "092", "토스뱅크"],
		["G", "054", "HSBC은행"],
		["G", "057", "JP모간체이스은행"],
		["G", "261", "교보증권"],
		["G", "267", "대신증권"],
		["G", "279", "DB금융투자"],
		["G", "287", "메리츠증권"],
		["G", "238", "미래에셋증권"],
		["G", "290", "부국증권"],
		["G", "240", "삼성증권"],
		["G", "291", "신영증권"],
		["G", "278", "신한금융투자"],
		["G", "266", "SK증권"],
		["G", "263", "HMC투자증권"],
		["G", "209", "유안타증권"],
		["G", "280", "유진투자증권"],
		["G", "265", "이베스트투자증권"],
		//["G", "292", "케이프투자증권"],  // 2024.08.12 제외
		["G", "264", "키움증권"],
		["G", "294", "한국포스증권"],
		["G", "270", "하나금융투자"],
		["G", "262", "하이투자증권"],
		["G", "243", "한국투자증권"],
		["G", "269", "한화투자증권"],
		["G", "218", "KB증권"],
		["G", "227", "KTB투자증권"],
		["G", "224", "BNK투자증권"],
		["G", "247", "NH투자증권"],
		["G", "225", "IBK투자증권"],
		["G", "288", "카카오페이증권"],
		//["G", "271", "토스증권"],
		
		["H", "004", "국민은행"],
		["H", "088", "신한은행"],
		["H", "027", "시티은행"],
		["H", "020", "우리은행"],
		["H", "081", "KEB하나"],
		["H", "023", "SC은행"],
		["H", "003", "기업은행"],
		["H", "011", "농협은행"],
		["H", "039", "경남은행"],
		["H", "031", "아이엠뱅크"],
		["H", "032", "부산은행"],
		["H", "034", "광주은행"] ); /* 가상계좌 광주은행 추가 202606*/

var mobileTermAgreeUrl = {
			"1" : "https://pcc.siren24.com/pcc_V3/agree_mvno.html"			// 개인정보 제3자 제공 동의
			, "2" : "https://pcc.siren24.com/pcc_V3/agree_privacy.html"		// 개인정보 제공 및 이용동의 안내
			, "3" : "https://pcc.siren24.com/pcc_V3/pcc_telecom_v2.html"	// 통신사 이용약관
			, "4" : "https://pcc.siren24.com/pcc_V3/agree_service.html"		// 서비스 이용약관
			, "5" : "https://pcc.siren24.com/pcc_V3/agree_identify.html"	// 고유식별정보 처리	
	};

!$(function(){
	initTextInputDefaultAction();
	initNumberInputDefaultAction();
	initMobileHeaderServiceInfoAction();
	replaceExternalLink();

	$("input[readonly]").attr("tabindex", "-1");
});

/**
 * 입력 필드 기본동작 설정
 * @alias 입력 필드 기본동작 설정
 */
function initInputDefaultAction() {
	initTextInputDefaultAction();
	initNumberInputDefaultAction();
}

/**
 * 텍스트 입력 필드 기본동작 설정<br>
 * 1. 특수문자 입력 방지(별도설정없이 전체적용)<br>
 *   - .skip_sc : 특수문자 입력방지 체크 적용안함<br>
 * 2. 최대길이 체크(maxlength 속성값을 기준으로 체크). input,textarea 필드 다음에 바로 p태그가 존재하는 경우 현재길이/최대길이 인디케이터 표시<br>
 *   - .check_maxlength : 최대길이 체크<br>
 *   - .check_maxbytelength : 최대byte길이 체크<br>
 * 3. 대/소문자 변환
 *   - uppercase : 대문자 변환
 *   - lowercase : 소문자 변환
 * @alias 텍스트 입력 필드 기본동작 설정
 */
function initTextInputDefaultAction(spcialCharsFilterList) {

	window["defaultSpcialCharsFilterList"] = /[<>|"'%&=`#]/;

	//text 길이 카운터 메세지 생성
	var _showLengthCounter = function(o) {
		var o = $(o);
		var maxlength = o.attr("maxlength");
		if (o.is(".check_maxlength,.check_maxbytelength")) {
			if (!isNull(maxlength)) {
				var length = o.is(".check_maxbytelength") ? o.val().len() : o.val().length;
				o.next("p").html(numberFormat(length) + " / " + numberFormat(maxlength));
			}
		}
	};

	if ($("input").not(".component_init_completed").length > 0 || $("textarea").not(".component_init_completed").length > 0) {

		$("input,textarea").not(".component_init_completed").each(function() {
			var $this = $(this);
			$this.keyup(function(e) {
				// 특수문자필터링
				if (!$this.is(".skip_sc")) {
					var filter = spcialCharsFilterList || defaultSpcialCharsFilterList;
					// filter가 null이거나 "" 이거나 undefined가 아닐경우
					// 특수 문자 필터링 처리
					if (filter) {
						if (filter.test($this.val())) {
							//다국어 메시지가 있는 업무일 경우 해당 메세지 출력(적하)
							var msg = getStr(executeFunction("getMsgCode", ["GE090001"]), "특수문자는 입력할 수 없습니다.");

							alertInfo(msg, function() {
								$this.val($this.val().split(filter).join(""));
							});
							e.preventDefault();
						}
					}
				}
				// 최대길이 체크
				if ($this.is(".check_maxlength,.check_maxbytelength")) {
					var maxlength = $this.attr("maxlength");
					if (!isNull(maxlength)) {
						var checklength = $this.is(".check_maxbytelength") ? $this.val().len() : $this.val().length;
						if (parseInt(maxlength) < checklength) {
							if ($this.is(".check_maxbytelength")) {
								$this.val($this.val().cut(parseInt(maxlength)));
							} else {
								$this.val($this.val().substring(0, parseInt(maxlength)));
							}
						}
						_showLengthCounter($this);
					}
				}
				if ($this.is(".uppercase")) {
					$this.val($this.val().toUpperCase());
				} else if ($this.is(".lowercase")) {
					$this.val($this.val().toLowerCase());
				}
			});

			if ($this.is(".check_maxlength,.check_maxbytelength")) {
				_showLengthCounter($this);
			}

			$this.addClass("component_init_completed");
		});
	}
}

/**
 * 숫자 입력 필드 기본동작 설정(class 명으로 설정)<br>
 *  - .nComma : 숫자포멧 실시간 적용<br>
 *  - .nComma.integer : 숫자포멧 실시간 적용(정수만 입력가능)<br>
 *  - .onlynum : 숫자만 입력가능<br>
 * @alias 숫자 입력 필드 기본동작 설정
 */
function initNumberInputDefaultAction() {

	$(".nComma").not(".nComma_init_completed").each(function(){
		$(this).keyup(function(event){

			var $this = $(this);
			var val = $this.val().replace(/[ ,]/g, "");
			var minus = false;
			if (val.substring(0, 1) == "-") {
				minus = true;
				val = val.substring(1);
			}
			val = val.replace(/[^0-9.]/g, "");
			var vArr = val.split(".");
			if (vArr[0] || vArr.length > 1) {
				vArr[0] = Number(vArr[0]) + "";
			}
			if (vArr.length > 1) {
				var underPoint = vArr.splice(1).join("");
				vArr.push(underPoint);
			}
			
			if ($this.is(".integer")) {
				val = vArr[0];
			} else {
				val = vArr.join(".");
			}

			if (val.length > 0) {
				$this.val((minus ? "-" : "") + numberFormat(val));
			} else {
				$this.val((minus ? "-" : ""));
			}
		});

		$(this).addClass("nComma_init_completed");
	});

	$(".onlynum").not(".onlynum_init_completed").each(function() {

		$(this).keyup(function(event) {
			var $this = $(this);
			if (!/^\d*$/.test($this.val())) {
				$this.val($this.val().replace(/[^\d]/g, ""));
			}
		});

		$(this).addClass("onlynum_init_completed");
	});
}

/**
 * @alias a태그 외부링크를 app사용을 위한 이벤트 콜로 일괄 변경
 */
function replaceExternalLink() {
	var links = $("#container,.dialog_content").find("a[href^='http'][target='_blank']");
	links.each(function(k, v) {
		var a = $(v);
		a.attr({
			"href"    : "#none",
			"onclick" : "openNewBrowser('" + a.attr("href") + "')",
			"title"   : "새창열기"
		});
		a.removeAttr("target");
	});
}

/**
 * @alias 메뉴id에 해당하는 메뉴 화면 웹/앱 브라우저 새창열기
 * 앱일 때도 브라우저로 새창열기
 * appBrowserYn : 디폴트 'Y' 앱일때 브라우저 새창 , N일때 앱뷰 새창
 */
function openMenuNewBrowser(paramMenuId, options, appBrowserYn){

	if(isNull(paramMenuId)) return;
	if(isNull(appBrowserYn)) appBrowserYn = "Y";


	var domainUrl = getDomainUrl("HH");
	if( isNull(domainUrl) ){
		return;
	}

	options = options || {};
	options.name = options.name || "_blank";

	var getMtdStr = "menuId=" + paramMenuId;

	var newUrl = location.protocol + "//" + domainUrl;
	newUrl += window["_HDMF_ACTION_URL_"] + "?" + getMtdStr;

	if(appBrowserYn == "N" &&  ENV_INFO.isApp ){
		callNative("openWindow", {url:newUrl});
	}else{
		openNewBrowser(newUrl, options)
	}

}

/**
 * @alias 모바일 인터넷 창구 헤더 서비스안내 팝업 버튼 이벤트 지정
 */
function initMobileHeaderServiceInfoAction() {

	if (ENV_INFO.isMobile) {

		var replaceBtn = function() {
			//_svcInfo_
			var btnArea = $("[id$='_svcInfoViewPop__svcInfo_'] .dialog_footer_btn");
			//팝업이 아직 생성되지 않았으면 100ms 후 재실행
			if (btnArea.length == 0) {
				setTimeout(replaceBtn, 100);
			} else {
				var layerObjId = $("[id$='_svcInfoViewPop__svcInfo_'] .dialog_wrap").attr("id");
				if (isNull(layerObjId)) {
					alertInfo("[개발오류] 레이어팝업 div.dialog_wrap 에 반드시 ID를 지정해야 합니다.");	//뜨면 안됨!!!
					return;
				}
				btnArea.html("");
				$("<button>").addClass("btn primary").append($("<span>확인</span>")).appendTo(btnArea).click(function() {
					if (!(window[layerObjId] instanceof LayerPopup)) {
						alertInfo("[개발오류] LayerPopup 생성시 사용한 ID와 레이어팝업 div.dialog_wrap ID를 동일하게 지정하세요.");	//뜨면 안됨!!!
						return;
					}
					window[layerObjId].layerClose();
				});
			}
		}

		if (window["HDMF_MENU"] != null) {
			var menuInfo = window["HDMF_MENU"].getMenuInfo(getBizMenuId());

			if (!isNull(menuInfo.svcInfoView)) {
				$("#spn_mbHeaderTooltip").click(function() {
					//실제서비스안내 팝업 ID가 __svcInfo_로 끝나기때문에 ID로 판단후 처리하는 서비스안내 공통 처리를 위해서 (마지막 '_'는 openLayerPopup에서 자동으로 붙으므로 지정안함) __svcInfo 붙여줌
					openLayerPopup(menuInfo.svcInfoView, "_svcInfoViewPop__svcInfo");
					setTimeout(replaceBtn, 100);
				});
			} else {
				$("#spn_mbHeaderTooltip").hide();
			}
		}
	}
}

/**
 * 평생계좌 제외
 *
 * @author as-is
 * @param bnkCd - 은행코드
 * @param actNo - 계좌번호
 */
function checkAllLifeActNo(bnkCd, actNo){
	var len = actNo.length;
	var fnum = "";

	if (bnkCd == "003") { // 기업
		if (len == "10" || len == "11") {
			// return false;
			return 'stop';
		}
	} else if (bnkCd == "004") { // 국민
		fnum = actNo.substring(0, 1);
		if (len == "11" && fnum == "9") {
			return 'confirm';
		}
	} else if (bnkCd == "011") { // 농협
		if (len == "10") {
			return 'confirm';
		}
	} else if (bnkCd == "012") { // 지역농협
		if (len == "10") {
			return 'confirm';
		}
	} else if (bnkCd == "020") { // 우리
		if (len == "10" || len == "11") {
			// return 'stop';
			return 'confirm';
		}
	} else if (bnkCd == "034") { // 광주
		fnum = actNo.substring(0, 2);
		if (fnum == "80") {
			return 'confirm';
		}
	} else if (bnkCd == "037") { // 전북
		fnum = actNo.substring(0, 1);
		if (fnum == "0") {
			return 'confirm';
		}
	} else if (bnkCd == "045") { // 새마을
		fnum = actNo.substring(0, 1);
		if (fnum == "8") {
			return 'confirm';
		}
	} else if (bnkCd == "088") { // 신한
		fnum = actNo.substring(0, 1);
		if (fnum == "0") {
			return 'confirm';
		}
	}
	return '';
}

/**
 * 은행코드로 은행명 가져오는 함수
 *
 * @author as-is
 * @param listType(필수) - 은행목록 타입 (공통 은행목록 배열 변수 참조)
 * @param bankCd(필수) - 은행코드
 * @return selectedText : 은행명
 * @example selBankNm("A", "088");
 */
function selBankNm(listType, bankCd){

	var selectedText = "";

	for (var i = 0; i < bankArr.length; i++) {
		if (bankArr[i][0] == listType) {
			if (bankArr[i][1] == bankCd) {
				selectedText = bankArr[i][2];
			}
		}
	}

	if (bankCd == "026" || bankCd == "021") {
		selectedText = "신한은행";
	} else if (bankCd == "025") {
		selectedText = "하나은행";
	} else if (bankCd == "006") {
		selectedText = "국민은행";
	} else if (bankCd == "230") {
		selectedText = "미래에셋증권";	//2021.03.25 사명변경
	}

	return selectedText;
}

/**
 * 업무부별 은행코드 가져오기 2013.09.30
 *
 * @author as-is
 * @param listType(필수) - 은행목록 타입 (공통 은행목록 배열 변수 참조)
 */
function getBankCdList(listType){
	var selectedCode = "";
	var index = 0;

	for (var i = 0; i < bankArr.length; i++) {
		if (bankArr[i][0] == listType) {
			if (parseInt(index) == 0) {
				selectedCode = bankArr[i][1];
			} else {
				selectedCode = selectedCode + ", " + bankArr[i][1];
			}
			index = (parseInt(index)) + 1;
		}
	}
	return selectedCode;
}

/**
 * 문자열에서 특정 문자 전체 치환
 * @alias 문자열에서 특정 문자 전체 치환
 * @param str - 검색단어
 * @param searchStr - 변환될 단어
 * @param replaceStr - 변환된 단어
 */
function replaceAll(str, searchStr, replaceStr){
	
	if (isNull(str)) {
		return str;
	}
	
	return str.replaceAll(searchStr, replaceStr);
}

/**
 * HTML 표현방식으로 변환
 * @alias HTML 표현방식으로 변환
 * @param str - HTML 표현방식으로 변환할 문자열
 */
function setHtmlReplace(str){
	str = replaceAll(str, "&lt;", "<");
	str = replaceAll(str, "&gt;", ">");
	str = replaceAll(str, "&quot;", "\"");
	str = replaceAll(str, "&apos;", "'");
	str = replaceAll(str, "&amp;", "&");
	str = replaceAll(str, "&nbsp;", " ");
	return str;
}

/**
 * string형식의 일자(yyyyMMdd)를 Date로 변경
 * @alias string형식의 일자(yyyyMMdd)를 Date로 변경
 * @author
 * @param date - 기준일자(yyyyMMdd)
 * @return Date형식의 날짜
 */
function parseDate(date) {
	if (isNull(date)) {
		return null;
	}
	date = date.replace(/[^\d]/g, "");
	if (!validateYMD(date)) {
		return null;
	}
	return new Date().setDateString(date, "yyyyMMdd");
}

/**
 * 현재 날짜 가져오기(클라이언트)
 * @alias 현재 날짜 가져오기(클라이언트)
 * @param sprt - 출력구분자
 * @example getToday("-");
 */
function getToday(sprt){
	sprt = getStr(sprt, "");
	var format = ["yyyy", "MM", "dd"].join(sprt);
	return new Date().format(format);
}

/**
 * 기준일자로 1년 후 날짜 가져오기(클라이언트)
 * @alias 기준일자로 1년 후 날짜 가져오기(클라이언트)
 * @author as-is
 * @param dateText - 기준일자
 * @param sprt - 출력구분자
 * @example getNextYearDay("-");
 */
function getNextYearDay(dateText, sprt) {
	if (isNull(dateText)) {
		return "";
	}
	dateText = dateText.replace(/[^\d]/g, "");
	sprt     = getStr(sprt, "");
	
	//윤달일 경우에는 다음해 2월 28일로 지정(계약테이블 기준)
	if (/0229$/.test(dateText)) {
		dateText = dateText.substring(0, 4) + "0228";
	}
	var stdDate = new Date();
	stdDate.setDateString(dateText);
	stdDate.setFullYear(stdDate.getFullYear() + 1);
	
	var formatArr = ["yyyy", "MM", "dd"];
	
	return stdDate.format(formatArr.join(sprt));
}

/**
 * @alias 농협/단위농협 체크리스트
 * HHIWLT382M.jsp, HHIWMT011P.jsp 에서 사용
 *
 * @author as-is
 * @param bankCd - 은행코드
 * @param bankNo - 계좌번호
 */
function getNhGyeChk(bankCd, bankNo){

	var newBnkCd = "";
	var oldBnkCd = bankCd; // model.getValue("/root/ui/ltmca160vo/ltmca921vo/regtFinaOrgCd");
	var refNhGyeJa = bankNo; // model.getValue("/root/ui/ltmca160vo/ltmca921vo/regtRegNo");

	if (refNhGyeJa == "") {
		return '';
	}

	// refNhGyeJa = trimStr(refNhGyeJa,"-");
	var tmpLength = refNhGyeJa.length;

	if (!(oldBnkCd == "011" || oldBnkCd == "012")) {
		return '';
	}

	// 계좌번호가 10자리인 경우
	if (tmpLength == 10) {
		var tmpNhGyeJa = refNhGyeJa.substr(9, 1);
		if (tmpNhGyeJa == "8") {
			newBnkCd = "011";
		}
	}

	// 계좌번호가 11/12자리인 경우
	else if (tmpLength == 11 || tmpLength == 12) {
		newBnkCd = "011";
	}

	// 계좌번호가 13자리인 경우
	else if (tmpLength == 13) {
		var tmpNhGyeJa = refNhGyeJa.substr(12, 1);
		if (tmpNhGyeJa == "1" || tmpNhGyeJa == "2") {
			newBnkCd = "011";
		} else if (tmpNhGyeJa == "3" || tmpNhGyeJa == "4" || tmpNhGyeJa == "5" || tmpNhGyeJa == "9") {
			newBnkCd = "012";
		}
	}

	// 계좌번호가 14자리인 경우
	else if (tmpLength == 14) {
		var tmpNhGyeJa = refNhGyeJa.substr(0, 3);
		var tmpNhGyeJa1 = refNhGyeJa.substr(6, 2);

		if (tmpNhGyeJa == "790" || tmpNhGyeJa == "791") {
			newBnkCd = "011";
		} else if (tmpNhGyeJa == "792") {
			newBnkCd = "012";
		} else if (tmpNhGyeJa1 == "64" || tmpNhGyeJa1 == "65") {
			newBnkCd = "011";
		} else if (tmpNhGyeJa1 == "66" || tmpNhGyeJa1 == "67") {
			newBnkCd = "012";
		} else {
			newBnkCd = "012";
		}
	}

	/*
	 * if(newBnkCd != "" && newBnkCd != oldBnkCd) {
	 * model.setValue("/root/ui/ltmca160vo/ltmca921vo/regtFinaOrgCd", newBnkCd);
	 * ipt_geagBkCd.dispatch("xforms-value-changed"); alertInfo("금융기관 코드가
	 * 변경되었습니다.(농협/지역농협)"); }
	 */

	return newBnkCd;
}

/**
 * @alias 입력값의 바이트 길이를 구하는 함수.
 * @author as-is
 * @param str - 금액
 * @return boolean
 */
function getByteLengthValue(str){
	var byteLength = 0;
	if (!isNull(str)) {
		byteLength = Number(str.len());
	}
	return byteLength;
}

/**
 * @alias 검색어 하이라이트 제거<br>
 * @param selector {String} 하이라이트 제거 대상지정을 위한 jquery selector<br>
 * @param highlightTag {String} 하이라이트처리를 위한 tag명 지정(default : span)<br>
 * @param highlightClass {String} 하이라이트처리를 위한 class명 지정(default : highlight)
 */
function clearHighlight(selector, highlightTag, highlightClass) {

	if (isNull(selector)) {
		return;
	}

	$(selector).each(function(k, v) {
		$(v).html(clearHighlightText($(v).text(), highlightTag, highlightClass));
	});
}

/**
 * @alias 검색어 하이라이트 제거<br>
 * @param bodyText {String} 하이라이트 제거할 문자열<br>
 * @param highlightTag {String} 하이라이트처리를 위한 tag명 지정(default : span)<br>
 * @param highlightClass {String} 하이라이트처리를 위한 class명 지정(default : highlight)
 */
function clearHighlightText(bodyText, highlightTag, highlightClass) {
	try {
		bodyText       = nvlt(bodyText, "");
		highlightTag   = nvlt(highlightTag, "span");
		highlightClass = nvlt(highlightClass, "highlight");

		if (isNull(bodyText)) {
			return bodyText;
		}

		var startTag = '<' + highlightTag + ' class="' + highlightClass + '">';
		var endTag   = '</' + highlightTag + '>';
		var srchExp  = new RegExp(startTag + "([^<]*)" + endTag);

		return bodyText.replace(srchExp, "$1");
	} catch(e) {
		return bodyText;
	}
}

/**
 * @alias 검색어 하이라이트 처리<br>
 * @param selector {String} 하이라이트 대상지정을 위한 jquery selector<br>
 * @param searchTerm {String} 검색어<br>
 * @param highlightTag {String} 하이라이트처리를 위한 tag명 지정(default : span)<br>
 * @param highlightClass {String} 하이라이트처리를 위한 class명 지정(default : highlight)
 * @param isAll {bool} 중복 검색 허용 구분자(default : false)
 */
function getHighlight(selector, searchTerm, highlightTag, highlightClass, isAll) {

	if (isNull(selector)) {
		return;
	}

	highlightTag   = nvlt(highlightTag, "span");
    highlightClass = nvlt(highlightClass, "highlight");
    isAll          = nvlt(isAll, false);

	var findResultList = [];

	$(selector).each(function(k, v) {
		var newTxt = getHighlightText($(v).text(), searchTerm, highlightTag, highlightClass, isAll);

		if (nvl(newTxt).indexOf(highlightClass) >= 0) {
			findResultList.push($(v));
		}

		$(v).html(newTxt);
	});

	return findResultList;
}

/**
 * @alias 검색어 하이라이트 처리<br>
 * @param bodyText {String} 하이라이트 처리할 문자열<br>
 * @param searchTerm {String} 검색어<br>
 * @param highlightTag {String} 하이라이트처리를 위한 tag명 지정(default : span)<br>
 * @param highlightClass {String} 하이라이트처리를 위한 class명 지정(default : highlight)
 * @param isAll {bool} 중복 검색 허용 구분자(default : false)
 */
function getHighlightText(bodyText, searchTerm, highlightTag, highlightClass, isAll) {
	try {
        bodyText       = nvlt(bodyText, "");
        searchTerm     = nvlt(searchTerm, "");
        highlightTag   = nvlt(highlightTag, "span");
        highlightClass = nvlt(highlightClass, "highlight");

    	if (isNull(bodyText)) {
    		return bodyText;
    	}
    	if (isNull(searchTerm)) {
    		return bodyText;
    	}

    	bodyText = clearHighlightText(bodyText, highlightTag, highlightClass);

    	var srchExp  = isAll? new RegExp("(" + searchTerm + ")", "g") : new RegExp("(" + searchTerm + ")"); 
    	// var srchExp  = new RegExp("(" + searchTerm + ")", "g");
    	var startTag = '<' + highlightTag + ' class="' + highlightClass + '">';
    	var endTag   = '</' + highlightTag + '>';

    	return bodyText.replace(srchExp, startTag + "$1" + endTag);
    } catch(e) {
        return bodyText;
    }
}

/**
 * 휴대폰 번호 유효성 체크
 * @param s {String} 휴대폰번호
 * @return {Boolean} bol
 */
function validateMobileNo(mpNo) {
	if (isNull(mpNo) || mpNo.length < 10 || mpNo.length > 11) {
		return false;
	}

	if (!equalsOr(mpNo.substring(0,3), "010|011|016|017|018|019")) {
		return false;
	}

	return true;
}

/**
 * @alias 자동차번호 유효성 체크
 * @param 입력된 자동차 번호
 * @return 0:형식오류, 1:정상, 2:이륜차번호
 */
function validateAutoNo(autoNo) {

	var result = 0;

	// 형식1체크 : 시도명2자 + 01~99 + 한글1자 + 0100~9999 or 01~99 + 한글1자 + 0100~9999
	if (/^([가-힣]{2})?(0[1-9]|[1-9][0-9])[가-힣](0[1-9][0-9]{2}|[1-9][0-9]{3})$/.test(autoNo)) {
		result = 1;
	}
	// 형식2체크 : 100~999 + 한글1자 + 0100~9999
	else if (/^[1-9][0-9]{2}[가-힣](0[1-9][0-9]{2}|[1-9][0-9]{3})$/.test(autoNo)) {
		result = 1;
	}
	// 형식3체크 : 임 + 숫자6자리
	else if (/^임[0-9]{6}$/.test(autoNo)) {
		result = 1;
	}
	// 형식4체크 : 시도명2자 + 시군구명1~3자 + 한글1자 + 0000~9999 (이륜차추가)
	else if (/^[가-힣]{2}[가~힣]{1,3}[가~힣][0-9]{4}$/.test(autoNo)) {
		result = 2;
	}
	// 형식5체크 : 0~9 + 한글1자 + 00000~99999 (이륜차체계 추가) 202603
	else if (/^[0-9][가~힣][0-9]{5}$/.test(autoNo)) {
		result = 2;
	}

	return result;
}

/**
 * @alias 생년월일 유효성 검증
 * @param birth {String} yyyyMMdd 형식의 생년월일
 */
function validateYMD(ymd) {
	try {
		var dt = new Date().setDateString(ymd, "yyyyMMdd");
		if (!dt) {
			return false;
		}
		var yyyy = ymd.substring(0, 4);
		var mm   = ymd.substring(4, 6);
		var dd   = ymd.substring(6, 8);

		//입력받은 yyyyMMdd가 실제 유효한 날짜인지 검증
		if (dt.format("yyyy") != yyyy) {
			return false;
		}
		if (dt.format("MM") != mm) {
			return false;
		}
		if (dt.format("dd") != dd) {
			return false;
		}

		return true;
	} catch (e) {
		return false;
	}
}

/**
 * Email 유효성검증
 * @alias Email 유효성검증
 * @param val1 {String} Eamil 주소 @ 앞부분 이나 전체 Email 주소. 전체 주소 지정시는 val2는 세팅하지 말것. 뒷자리만 체크할 경우 false로 지정.
 * @param val2 {String} Email 주소 @ 뒷부분. 앞자리만 체크할 경우 false로 지정.
 * @returns {Boolean}
 */
function validateEmail(val1, val2) {

	var checkEmail = "";
	var checkType  = "A";
	if (arguments.length == 1) {
		checkEmail = nvl(val1);
	} else if (arguments.length == 2) {
		if (val1 === false) {
			checkType = "L";
			checkEmail = nvl(val2);
		} else if (val2 === false) {
			checkType = "F";
			checkEmail = nvl(val1);
		} else {
			checkType = "A";
			checkEmail = nvl(val1) + "@" + nvl(val2);
		}
	}

	if (checkEmail.length == 0 || checkEmail == "@") {
		return false;
	}

	if (checkType == "A") {			//전체 체크
		return /^.+@([a-z-0-9_\-]+)(\.[a-z-0-9_\-]+)*(\.[a-z]+)$/.test(checkEmail);
	} else if (checkType == "F") {	//앞자리 체크
		return /^.+$/.test(checkEmail);
	} else if (checkType == "L") {	//뒷자리 체크
		return /^([a-z-0-9_\-]+)(\.[a-z-0-9_\-]+)*(\.[a-z]+)$/.test(checkEmail);
	}

	return false;
}

/**
 * @alias 가상주민번호 생성
 * @param birth {String} 생년월일
 * @param gender {String} 성별(1:남자, 2:여자)
 */
function makeFakeRegNo(birth, gender) {

	if (!validateYMD(birth)) {
		return "";
	}

	gender = Number(gender);
	var fakeRegNo = "";
	var yyyy = birth.substring(0, 4);

	if (Number(yyyy) >= 2000) {
		gender += 2;
	}

	fakeRegNo = birth.substring(2) + String(gender) + "000000";

	return fakeRegNo;
}

/**
 * 생년월일을 이용한 만나이 계산
 *
 * @alias 생년월일(yyyyMMdd)를 이용한 만 나이 계산
 * @param date {String} 생년월일(yyyyMMdd)
 */
function calcFullAge(date){
	return calcFullAgeAtTheTime(date, getToday());
}

/**
 * 특정기준일의 생년월일을 이용한 만나이 계산
 *
 * @alias 생년월일(yyyyMMdd)를 이용한 만 나이 계산
 * @param date {String} 생년월일(yyyyMMdd)
 * @param baseDt {String} 기준일(yyyyMMdd)
 */
function calcFullAgeAtTheTime(date, baseDt){

	if (isNull(date)) {
		alertInfo("생년월일이 입력되지 않았습니다.");
		return;
	}
	if (isNull(baseDt)) {
		alertInfo("기준일이 입력되지 않았습니다.");
		return;
	}

	date   = date.replace(/[^0-9]/g, "");
	baseDt = baseDt.replace(/[^0-9]/g, "");

	if (date.length != 8) {
		alertInfo("생년월일의 형식이 올바르지 않습니다.");
		return;
	}
	if (baseDt.length != 8) {
		alertInfo("기준일의 형식이 올바르지 않습니다.");
		return;
	}

	var txtYear = date.substring(0, 4);
	var txtMm = date.substring(4, 6);
	var txtDd = date.substring(6);

	var curYear = baseDt.substring(0, 4);
	var curMonth = baseDt.substring(4, 6);
	var curDay = baseDt.substring(6);

	var tmp_age = curYear - txtYear; // 책임개시일 년- 생년
	var mth = txtMm; // 책임개시일 월
	var daygab = txtDd; // 책임개시일 일
	var tmp_mth = curMonth - mth; // 책임개시일 월- 생월
	var tmp_day = curDay - daygab; // 책임개시일 일- 생일

	if (tmp_mth == 0) {
		if (tmp_day < 0) {
			tmp_age--;
		}
	} else if (tmp_mth < 0) {
		tmp_age--;
	}

	return tmp_age;
}

/**
 * 보험나이 계산
 * @alias 보험나이 계산
 * @param inagInsStDt {String} 보험시작일자 (ex : 20130804)
 * @param birth {String} 생년월일 or 주민번호. 길이가 8자리일 경우 yyyyMMdd 형식의 생년월일, 6자리(1900년대로 계산함), 7자리, 13자리일 경우 주민번호로 간주.
 * @return number
 */
function calcInsAge(inagInsStDt, birth){

	if (!/^\d{8}$/.test(inagInsStDt)) {
		alertInfo("보험시작일자를 입력해 주세요.");
		return;
	}

	if (!/^\d+$/.test(birth) || birth.length < 6) {
		alertInfo("생년월일을 입력해 주세요.");
		return;
	}

	//8자리는 yyyyMMdd 형식의 날짜로 판단하여 추가작업하지 않음
	if (birth.length != 8) {
		//6자리는 1900년대 yyMMdd로 간주
		if (birth.length == 6) {
			birth = "19" + birth;
		}
		//그외에는 주민번호 뒤 1자리를 기준으로 계산
		else if (birth.length > 6) {
			var type = birth.substring(6, 7);
			birth = birth.substring(0, 6);

			if (equalsOr(type, "1|2|5|6")) {
				birth = "19" + birth;
			} else if (equalsOr(type, "3|4|7|8")) {
				birth = "20" + birth;
			} else {
				birth = "19" + birth;
			}
		}
	}

	var curYYYY = parseInt(inagInsStDt.substring(0, 4), 10);
	var curMM   = parseInt(inagInsStDt.substring(4, 6), 10);
	var curDD   = parseInt(inagInsStDt.substring(6, 8), 10);

	var rsnYYYY = parseInt(birth.substring(0, 4), 10);
	var rsnMM   = parseInt(birth.substring(4, 6), 10);
	var rsnDD   = parseInt(birth.substring(6, 8), 10);

	var yy = curYYYY - rsnYYYY; // 현재 년- 생년
	var mm = curMM - rsnMM; 	// 현재 월- 생월
	var dd = curDD - rsnDD; 	// 현재 일- 생일

	var age = 0;

	if (mm > 6) {
		age = yy + 1;
	} else if (mm == 6) {
		if (dd < 0) {
			age = yy;
		} else {
			age = yy + 1;
		}
	} else if (mm == -6) {
		if (dd < 0) {
			age = yy - 1;
		} else {
			age = yy;
		}
	} else if (mm < -6) {
		age = yy - 1;
	} else {
		age = yy;
	}
	return age;
}

/**
 *  만연령과 보험연령 계산 
 * @alias 보험나이 계산
 * @param stDate 기준일자 
 * @param regNo 주민번호 
 * @param gubun 구분(만 연령:"0",보험연령 :"1 or null", 2 : fullAge, insuredAge, birthDate) 
 * @return fullAge 만연령
 * @return insuredAge 보험연령 @ ex):"3"
 */
function calculateAge(regNo, stDate, gubun) { 
	var fullYYYY;   // 년도계산
	var calCurYY;   // 비교계산 년
	var calCurMM;   // 비교계산 월
	var fullAge;    // 만 연령
	var insuredAge; // 보험연령
	var age;        // 연령
	// 기준일자로 년, 월, 일 생성
	var stDateYYYY = parseFloat(stDate.substring(0, 4)); // 기준년
	var stDateMM = parseFloat(stDate.substring(4, 6));   // 기준월
	var stDateDD = parseFloat(stDate.substring(6, 8));   // 기준일
	// 주민번호로 년, 월, 일, 구분코드 생성
	var regYY = parseFloat(regNo.substring(0, 2)); // 주민번호년
	var regMM = parseFloat(regNo.substring(2, 4)); // 주민번호월
	var regDD = parseFloat(regNo.substring(4, 6)); // 주민번호일
	var regCat = regNo.substring(6, 7); 		   // 주민구분코드
	// 주민번호의 년과 구분 코드로 연도 계산
	if ((regYY >= 0 && regYY <= 40)
			&& ((regCat == "3" || regCat == "4" || regCat == "7" || regCat == "8"))) {
		fullYYYY = regYY + 2000;
	} else {
		fullYYYY = regYY + 1900;
	}
	var fullDate = fullYYYY + regNo.substring(2, 4) + regNo.substring(4, 6);
	if (regNo == "0000001000001" || parseFloat(fullDate) > parseFloat(stDate)) {
		fullAge = 0;
		insuredAge = 0;
	} else {
		if (stDateDD < regDD) {
			stDateMM = stDateMM - 1;
		}
		if (stDateMM < regMM) {
			stDateMM = stDateMM + 12;
			stDateYYYY = stDateYYYY - 1;
		}
		calCurMM = stDateMM - regMM;

		// 만 연령 계산
		calCurYY = stDateYYYY - fullYYYY;
		fullAge = calCurYY;

		// 보험연령 계산
		if (calCurMM >= 6) {
			calCurYY = calCurYY + 1;
		}
		insuredAge = calCurYY;
	}

	// 구분값에 의한 값 return
	if (gubun == "0") {
		age = fullAge; // 만 연령
	} else if (gubun == "2") {
		age = {
			"fullAge" : fullAge,
			"insuredAge" : insuredAge,
			"birthDate" : fullDate
		};
	} else if (gubun == "3") {
		age = {
				"fullAge" : fullAge,
				"fullAgeMM" : calCurMM
			};
	} else {
		age = insuredAge; // 보험연령
	}

	return age;

}

/**
 * 두 날짜간 일자 차이를 리턴
 *
 * @param date1 - 시작일자
 * @param date2 - 종료일자
 * @return String
 */
function getDayBetween(date1, date2){
	date1 = date1.replace(/[^0-9]/g, "");
	date2 = date2.replace(/[^0-9]/g, "");
	var dt1m = Number(date1.substring(4, 6)) - 1;
	var dt2m = Number(date2.substring(4, 6)) - 1;

	var dt1 = new Date(date1.substring(0, 4), dt1m, date1.substring(6, 8));
	var dt2 = new Date(date2.substring(0, 4), dt2m, date2.substring(6, 8));
	var interval = dt2 - dt1;

	var day = 1000 * 60 * 60 * 24;

	return parseInt(interval / day, 10);
}

/**
 * 날짜 포맷팅
 * @alias 날짜 포맷팅
 * @param str - 날짜 변수
 * @param key - 포맷팅할 특수기호 ( / , - )
 */
function setFormatDate(str, key){
	var val = "";
	if (!isNull(str)) {
		if (str.length > 8) {
			alert("8자리가 아닙니다.");
			return false;
		}
		val = str.substring(0, 4) + key + str.substring(4, 6) + key + str.substring(6, 8);
	}

	return val;
}

/**
 * TEXTFIELD VALUE 특수문자 삭제
 * @alias TEXTFIELD VALUE 특수문자 삭제
 * @param id {String} 값이 들어있는 ID 나 개체
 * @param rep {Strubg} 없앨려는 특수문자 목록. 없애려는 특수문자를 모두 하나의 String값으로 지정.
 * @return str
 */
function delSpecialChar(id, rep){
	var str = "";
	if (typeof id === "string") {
		str = $('#' + id).val();
	} else {
		str = $(id).val();
	}

	return delSpecialCharFromText(str, rep);
}

/**
 * TEXT 특수문자 삭제
 * @alias TEXT 특수문자 삭제
 * @param text {String} 특수문자를 삭제할 문자열
 * @param rep {String} 없앨려는 특수문자 목록. 없애려는 특수문자를 모두 하나의 String값으로 지정.
 * @return str
 */
function delSpecialCharFromText(text, rep) {
	if (!rep) {
		return text;
	}
	rep = "[" + rep.replace(/([\^\\\-\[\]])/g, "\\$1") + "]";
	var regexp = new RegExp(rep, "g");
	return text.replace(regexp, "");
}

/**
 * 이전/이후 날짜 가져오기
 *
 * @author as-is
 * @param date - 기준일자(yyyyMMdd)
 * @param num - 계산일수(number)
 * @return 계산된 날짜
 */
function getAddDate(date, num){

	date = date.replace(/[^0-9]/g, "");
	var yy = parseInt(date.substring(0, 4), 10);
	var mm = parseInt(date.substring(4, 6), 10);
	var dd = parseInt(date.substring(6, 8), 10);

	var stdDate = new Date(yy, mm - 1, dd);

	var newDate = stdDate;
	newDate.setDate(stdDate.getDate() + num);

	var newYY = newDate.getFullYear();
	var newMM = newDate.getMonth() + 1;
	if (newMM < 10) {
		newMM = "0" + newMM;
	}
	var newDD = newDate.getDate();

	// 2013-10-10 추가
	if (newDD < 10) {
		newDD = "0" + newDD;
	}

	return newYY + "" + newMM + "" + newDD;
}

/**
 * 현재 달의 1일 가져오기(클라이언트)
 * @alias 현재 달의 1일 가져오기(클라이언트)
 * @author as-is
 * @param sprt - 출력구분자
 * @example getFirstDate("-");
 */
function getFirstDate(sprt){
	var d = new Date();
	var format = [];
	sprt = nvl(sprt, "");
	d.setDate(1);

	format[0] = d.format("yyyy");
	format[1] = d.format("MM");
	format[2] = d.format("dd");

	return format.join(sprt);
}

/**
 * 셀렉트박스 생성
 * @alias 셀렉트박스 생성
 * @author N01284
 * @param objId {String} 셀렉트박스 id
 * @param list {Array} 데이터배열 [{code:"code1",label:"label1"},{code:"code2",label:"label2"},...] 혹은 [value, value, ...] 로 지정. 두번째 케이스는 code, label 을 동일값으로 세팅한다.
 * @param option {Object}
 * @param option.code {String} option의 value로 사용할 필드명 (default:"code")
 * @param option.label {String|Function} option의 라벨로 사용할 필드명이나 formatting 함수. 함수선언시 파라메터는 현재 처리중인 row의 JSON Object를 받는다. (default:"label")
 * @param option.useAllYn {Boolean|String} 전체옵션 사용여부 true|"true"|"Y"|"y" (default:false)
 * @param option.allValue {String} 전체옵션사용시 value (default:"")
 * @param option.allLabel {String} 전체옵션사용시 label (default:"전체")
 * @param option.useSelectYn {Boolean|String} 선택옵션 사용여부 true|"true"|"Y"|"y" (default:false)
 * @param option.selectValue {String} 선택옵션사용시 value (default:"")
 * @param option.selectLebel {String} 선택옵션사용시 label (default:"선택")
 * @param option.allPosition {String} 전체옵션사용시 목록에서 해당값 위치. T:목록최상단, B:목록최하단(default:"T")<br>
 *                                    all, select 모두 사용하고 모두 상단위치인 경우 select가 먼저 목록에 표시된다.
 * @param option.appendYn {Boolean|String} 추가여부 true|"true"|"Y"|"y" (default:false)
 * @param defaultValue {String|Number} selectbox 생성후 기본값 세팅이 필요할 경우 값 세팅. 숫자로 세팅할경우 인덱스값으로 간주.
 * @return {Array[]} data
 */
function setSelectBox(comboId, data, option, defaultValue) {

	option = option || {};
	option.code = getStr(option.code, "code");
	option.label = option.label || "label";
	option.useAllYn = getBoolean(option.useAllYn, false);
	option.allValue = getStr(option.allValue, "");
	option.allLabel = getStr(option.allLabel, "전체");
	option.useSelectYn = getBoolean(option.useSelectYn, false);
	option.selectValue = getStr(option.selectValue, "");
	option.selectLabel = getStr(option.selectLabel, "선택");
	option.allPosition = getStr(option.allPosition, "T");
	option.appendYn = getBoolean(option.appendYn, false);

	var comboObj = $("#" + comboId);

	if (comboObj.length == 0) return;
	if (!data) {
		data = [];
	}

	if (!option.appendYn) {
		comboObj.find("option").remove();
	}

	var selectObj;
	var allObj;
	if (option.useSelectYn) {
		selectObj = $("<option/>").attr("value", option.selectValue).html(option.selectLabel);
	}
	if (option.useAllYn) {
		allObj = $("<option/>").attr("value", option.allValue).html(option.allLabel);
	}

	if (selectObj) {
		selectObj.appendTo(comboObj);
	}

	if (allObj && option.allPosition == "T") {
		allObj.appendTo(comboObj);
	}

	$(data).each(function(k, v) {
		var c, l;
		if (typeof v !== "object") {
			c = v;
			l = v;
		} else if (typeof option.label === "function") {
			c = v[option.code];
			l = option.label.call(window, v);
		} else {
			c = v[option.code];
			l = v[option.label];
		}
		var opt = $("<option/>").attr("value", c).html(l);

		if (!isNull(v["optValue1"])) {
			opt.data("optValue1", v["optValue1"]);
		}
		if (!isNull(v["optValue2"])) {
			opt.data("optValue2", v["optValue2"]);
		}
		if (!isNull(v["optValue3"])) {
			opt.data("optValue3", v["optValue3"]);
		}
		if (!isNull(v["optValue4"])) {
			opt.data("optValue4", v["optValue4"]);
		}
		opt.appendTo(comboObj);
	})

	if (allObj && option.allPosition == "B") {
		allObj.appendTo(comboObj);
	}

	if (defaultValue !== null && defaultValue !== undefined) {
		if (typeof defaultValue === "number") {
			comboObj.prop("selectedIndex", defaultValue);
		} else {
			comboObj.val(defaultValue);
		}
	}
}

/**
 * 함수를 실행한다. <br/>
 * 1. 함수를 직접 파라메터로 넘길 경우 해당 함수를 수행(target 옵션 무시)<br/>
 * 2 String으로 함수명을 넘길 경우 해당 함수를 target영역에서 찾아서 수행.<br/>
 * @alias 함수 호출
 * @param func {function|String}  실행할 함수명 혹은 함수
 * @param params {Array|Object}   파라메터. 파라메터가 여러개일 경우 배열로 세팅. 하나일 경우 값으로 세팅 가능.
 * @param target {boolean|Object} 함수를 실행할 target window를 지정. true/false로 부모창에서 실행할지 여부 지정. 기본값 false.
 *                                 Object로는 window 및 iframe 세팅 가능.
 * @since 2021.08.27 김동규 신규작성
 * @dependency jquery
 */
function executeFunction(func, params, target) {

    var rtnVal = null;
    var winObj = window;

    if (!func || isNull(func)) {
        console.log("function is null.");
        return;
    }

    if (!params) {
        params = [];
    } else if (!(params instanceof Array)) {
        params = [params];
    }

    if (typeof target == "boolean" && target) {
        winObj = getParentWindow();
    } else if (target) {
        if (target instanceof Window || (target.constructor && target.constructor.prototype.toString().indexOf("Window") >= 0)) {
            winObj = target;
        } else if (target instanceof HTMLIFrameElement) {
            winObj = target.contentWindow;
        } else if (typeof target === "string") {
            if (!target.startsWith("#")) {
                target = "#" + target;
            }
            if ($(target)[0] && $(target)[0].contentWindow) {
                winObj = target.contentWindow;
            }
        }
    }

    try {
        if (typeof func === "function") {
            rtnVal = func.apply(null, params);
        } else if (typeof func == "string") {
            var funcArr = func.split(".");
            if (funcArr.length == 1) {
                if (typeof winObj[funcArr[0]] == "function") {
                    rtnVal = winObj[funcArr[0]].apply(null, params);
                } else {
                    console.log("function [" + func + "] is not found.");
                }
            } else {
                var obj = winObj;

                for (var i = 0; i < funcArr.length; i++) {
                    obj = obj[funcArr[i]];
                    if (!obj) {
                        break;
                    }
                }
                if (obj) {
                    if (typeof obj == "function") {
                        rtnVal = obj.apply(null, params);
                    }
                } else {
                    console.log("function [" + func + "] is not found.");
                }
            }
        }
    } catch (e) {
        console.log("function [" + func + "] execute fail. : " + e);
    }
    func = null;
    return rtnVal;
}

/**
 * @alias 숫자를 한글로 표현
 * @param v
 * @param showOne {Boolean} 1표시여부. 십단위인 경우 true : 일십, false : 십 형식으로 표현(default : false)
 * @returns
 */
function numberFormatFullKor(v, showOne) {
	
	var nn = ["영", "일", "이", "삼", "사", "오", "육", "칠", "팔", "구"];
	var su = ["", "십", "백", "천"];
	var bu = ["", "만", "억", "조", "경", "해"];
	var sign = "";
	
	if (isNull(v)) {
		return nn[0];
	}
	
	showOne  = getBoolean(showOne);
	
	if (/^-/.test(v)) {
		sign = "마이너스";
		v = v.replace(/^-/, "");
	}
	v = (v + "").split(".")[0];
	
	var arr    = [];
	var token  = "";
	var result = "";
	//숫자 역순으로 배열 세팅
	v = reverseString(v);
	do {
		token = v.substring(0, 4);
		v = v.substring(4);
		arr.push(token);
	} while(!isNull(v));

	for (var idx in arr) {
		var korFormat = "";
		var tokenArr = arr[idx].split("");
		for (var tokenIdx = 0; tokenIdx < tokenArr.length; tokenIdx++) {
			var t = tokenArr[tokenIdx];
			if (t == "0") {
				t = "";
			} else if (t == "1") {
				if (showOne || isNull(su[tokenIdx])) {
					t = nn[Number(t)] + su[tokenIdx];
				} else {
					t = su[tokenIdx];
				}
			} else {
				t = nn[Number(t)] + su[tokenIdx];
			}
			korFormat = t + korFormat;
		}
		
		if (!isNull(korFormat)) {
			result = korFormat + bu[idx] + result;
		}
	}
	
	return sign + result;
}

/**
 * 조, 억, 만 단위로 숫자를 끊어 단위를 한글로 처리. 소수점이하는 버림<br>
 * 10 -> 10<br>
 * 100000 -> 10만<br>
 * 1000000000 -> 10억<br>
 * 10000001000 -> 100억1000<br>
 * @alias 숫자 포멧팅
 */
function numberFormatKor(v) {
	var postFixArr = ["", "만", "억", "조", "경"];

	v = (v + "").split(".")[0];
	var remain = v.length % 4;
	if (remain != 0) {
		v = (new Array(4 - remain)).fill("0").join("") + v;
	}

	var arr    = [];
	var token  = "";
	var result = "";
	do {
		token = v.substring(v.length - 4);
		v = v.substring(0, v.length - 4);
		arr.push(Number(token));
	} while(!isNull(v));

	for (var idx in arr) {
		if (arr[idx] > 0) {
			result = numberFormat(arr[idx]) + postFixArr[idx] + result;
		}
	}

	return result;
}

/**
 * @alias 숫자 포멧팅
 * @param v {String|Number} 포멧팅할 숫자
 * @param f {String} 포멧<br>
 *          - # : 일반 숫자 3자리 ',' 처리만 수행. 소수점이하 숫자가 존재할경우 소수점은 그대로 반환<br>
 *          - #,###{소수부포멧} : 일반 숫자 3자리 ',' 처리만 수행.<br>
 *          - 0#{소수부포멧} : 0을 포함한 포멧의 자리수보다 넘겨받은 숫자의 자리수가 작을 경우 앞을 0으로 체움<br>
 *          - {정수부포멧}.# : 소수부의 #개수만큼 소수점 표시(반올림). #개수보다 소수점 이하 자리수가 짧을경우 값만큼만 자리수 표시<br>
 *          - {정수부포멧}.#0 : 소수부의 0을포함한 #개수만큼 소수점 표시(반올림). #개수보다 소수점 이하 자리수가 짧을경우 모자란 자리수만큼 0을 체움<br>
 * @returns
 */
function numberFormat(v, f) {
	if (isNull(v)) {
		v = 0;
	}
	if (!f) {
		f = "#";
	}
	//기본 포멧
	if ("#" === f) {
		return getCommaNum(v);
	}

	var fmtMinus = false;
	var regexp = /-?(#,###|0?#+)(\.#+0?)?/;
	var realFormat = "#";
	if (regexp.test(f)) {
		realFormat = regexp.exec(f)[0];
	}

	if (realFormat.indexOf("-") == 0) {
		fmtMinus = true;
		realFormat = realFormat.substring(1);
	}
	if (fmtMinus) {
		v = v * -1;
	}

	var fvArr = [];
	var varr = (v + "").split(".");
	var farr = realFormat.split(".");
	var v1 = varr[0]
	var v2 = varr[1]
	var f1 = farr[0];
	var f2 = farr[1];

	if ("#" === f1) {
		v1 = getCommaNum(v1);
	} else if ("#,###" === f1) {
		v1 = getCommaNum(v1);
	} else if (/^0#+$/.test(f1)) {
		v1 = lpad(v1, f1.length, "0");
	}
	fvArr.push(v1);

	if (f2) {
		if (/^#+$/.test(f2)) {
			if (v2) {
				v2 = Number("0." + v2);
				v2 = Number(v2.toFixed(f2.length)) + "";
				v2 = v2.split(".")[1];
			}
		} else if (/^#+0$/.test(f2)) {
			if (!v2) {
				v2 = "0";
			}
			v2 = Number("0." + v2);
			v2 = v2.toFixed(f2.length);
			v2 = v2.split(".")[1];
		}
		if (v2) {
			fvArr.push(v2);
		}
	}

	return f.replace(regexp, fvArr.join("."));
}

/**
 * 날짜 포멧팅 <br/>
 * 날짜 지정 형식으로 yyyy | yy | MM | dd | HH | mm | ss 사용가능
 * @alias 날짜 포멧팅
 * @param v 포멧팅할 날짜
 * @param oldformat {String}  기존 포멧. newformat을 지정하지 않을 경우 해당 파라메터에 newformat을 지정. oldformat은 입력값 특수문자 제거후 길이에 따라 판단. (4자리:MMdd, 6자리:yyyyMM, 8자리:yyyyMMdd, 8자리초과:yyyyMMddHHmmss)
 * @param newformat ?{String} 변경할 포멧
 * @returns
 */
function dateFormat(v, oldformat, newformat) {

	if (!v) return "";

	var plainValue = v;
	if (arguments.length == 2) {	//format을 하나만 지정한경우 newformat으로취급
		plainValue = v.replace(/[^\d]/g, "");
		newformat = oldformat;
		if (plainValue.length == 4) {
			oldformat = "MMdd";
		} else if (plainValue.length == 6) {
			oldformat = "yyyyMM";
		} else if (plainValue.length == 8) {
			oldformat = "yyyyMMdd";
		} else if (plainValue.length > 8) {
			oldformat = "yyyyMMddHHmmss";
			plainValue = (plainValue + "000000").substring(0, 14);
		} else {
			return v;
		}
	} else if (arguments.length == 1) {
		return v;
	}

	var d = new Date();
	d.setDateString(plainValue, oldformat);
	return d.format(newformat);
}

/**
 * @alias 문자열 포멧팅
 * @param v {String} 포멧팅할 문자열
 * @param format {String} 문자치환키인 'A'와 포멧 문자로 구성된 포멧형식 ex) AAA-AA-AAAAA. <br/>
 *                        우측정렬일 경우 우측에 '<' 추가 ex) AAA-AA-AAAAA<
 * @returns
 */
function stringFormat(v, format) {

	if (isNull(v)) {
		return "";
	}

	var result = "";
	var valueArr = v.split("");
	var formatArr;
	if (format.endsWith("<")) {
		format = format.substring(0, format.length - 1);
		formatArr = format.split("");
		for (var i = formatArr.length - 1; i >= 0; i--) {
			if (formatArr[i] == "A") {
				var token = valueArr.pop();
				if (token === undefined) {
					formatArr = formatArr.slice(i + 1);
					break;
				}
				formatArr[i] = token;
			}
		}
	} else {
		formatArr = format.split("");
		for (var i = 0; i < formatArr.length; i++) {
			if (formatArr[i] == "A") {
				var token = valueArr.shift();
				if (token === undefined) {
					formatArr = formatArr.slice(0, i - 1);
					break;
				}
				formatArr[i] = token;
			}
		}
	}

	return formatArr.join("");
}

/**
 * @alias 전화번호포멧팅
 * @param v {String} 전화번호
 * @param separator {String} 전화번호 구분자. (default '-')
 * @returns
 */
function telFormat(v, separator) {

	if (!v) {
		return "";
	}

	if (!separator) {
		separator = "-";
	}

	if (v.length <= 4) {
		return v;
	} else if (v.length <= 8) {
		return v.substring(0, v.length - 4) + separator + v.substring(v.length - 4);
	} else {
		if (v.substring(0, 2) == "02") {
			return v.substring(0, 2) + separator + v.substring(2, v.length - 4) + separator + v.substring(v.length - 4);
		} else if (v.substring(0, 1) == "0") {
			return v.substring(0, 3) + separator + v.substring(3, v.length - 4) + separator + v.substring(v.length - 4);
		} else {
			return v.substring(0, v.length - 8) + separator + v.substring(v.length - 8, v.length - 4) + separator + v.substring(v.length - 4);
		}
	}
}

/**
 * @alias 파일사이즈포멧팅
 * @param size {Number} 파일크기(Byte)
 * @param range {String|Array} 표현범위 지정. (지정가능 표현식 : B, KB, MB, GB, TB). 'FIX', 'MIN:MAX' 형식으로 지정. 지정하지 않을 경우 자동. (default '')
 * @param point {Number} 소수점 아래 표현 길이 (default 0)
 * @returns
 */
function filesizeFormat(size, range, point) {
	try {
		var UNIT = ["B", "KB", "MB", "GB", "TB"];
		var min, max;
		var minIdx, maxIdx;

		size = parseInt(size);
		if (!range) {
			min = UNIT[0];
			max = UNIT[UNIT.length - 1];
		} else if (range.indexOf(":") > 0) {
			range = range.split(":");
			min = range[0];
			max = range[1];
		} else if (range.length > 0) {
			min = range;
			max = range;
		}
		if (!point || point < 0) {
			point = 0;
		}

		minIdx = UNIT.indexOf(min);
		maxIdx = UNIT.indexOf(max);

		var tempSize = size;
		var idx = minIdx;
		for (; idx <= maxIdx; idx++) {
			var calcSize = tempSize / Math.pow(1024, idx);
			if (calcSize < 1024) {
				tempSize = calcSize;
				break;
			}
		}
		tempSize = tempSize.toFixed(point);
		return tempSize + UNIT[idx];
	}catch(e){
		return "0" + UNIT[0];
	}
}

/**
 * @alias null체크 하여 기본값 반환
 * @param value 체크값
 * @param defaultValue null일 경우 반환할 기본값 (default : "");
 * @returns
 */
function nvl(value, defaultValue) {
	if (defaultValue === null || defaultValue === undefined) {
		defaultValue = "";
	}
	if (value === null || value === undefined) {
		return defaultValue;
	}
	return value;
};

/**
 * @alias null체크 하여 기본값 반환. 입력값 체크시 공백으로만 이루어진 문자열도 NULL로 취급.
 * @param value 체크값
 * @param defaultValue null일 경우 반환할 기본값 (default : "");
 * @returns
 */
function nvlt(value, defaultValue) {
	if (defaultValue === null || defaultValue === undefined) {
		defaultValue = "";
	}
	if (value === null || value === undefined || (typeof value === "string" && /^\s*$/.test(value))) {
		return defaultValue;
	}
	return value;
};

/**
 * @alias 특정 문자열 목록에 value가 존재하는지 판단
 * @param value {String} 체크값
 * @param compArr {String} '|'로 구분된 비교대상 목록
 * @returns {Boolean}
 */
function equalsOr(value, compArr) {

	if (isNull(value) || isNull(compArr)) {
		return false;
	}
	value   = value + "";
	compArr = compArr.split("|");

	if (compArr.length == 0) {
		return false;
	}

	for (var idx in compArr) {
		if (compArr[idx] == value) {
			return true;
		}
	}

	return false;
}

/**
 * <pre>
 * 페이지 렌더링 처리.
 *  1-1. 화면에 지정된 Handlebars 템플릿 처리. Handlebar템플릿 선언에 아래의 속성값을 지정하여 rendering 처리를 수행한다.<br>
 *       templete을 생성되어야할 본문위치에 지정시키고 id와 render-target 을 동일값으로 지정하면 해당 템플릿위치에 html이 대체되어 생성된다.<br>
 *    - render-target (필수) : 렌더링된 html을 표시할 화면 영역 ID<br>
 *    - render-paging (옵션) : 렌더링된 html의 페이징 처리가 필요할 경우 화면에 makePagingVO 함수로 선언된 pageVO의 변수명(전역으로 생성필요)을 지정. ALL 로 지정할 경우 페이징 없는 목록 처리.<br>
 *    - render-data-target(옵션) : 넘겨받은 json내의 특정 객체를 기준으로 랜더링 할 경우 해당 객체 명을 지정. json.data1 객체가 존재할때 render-data-target="data1"으로 지정할경우 해당 템플릿은 renderPage(json.data1) 과 같은 동작이 수행된다.
 *    - render-total-row-count (옵션) : 목록 렌더링시 render-paging = "ALL"일때 목록 건수를 판단하기 위한 필드명 지정. 한 화면에 목록을 여러개 그릴 때 별도 목록 건수 필드가 필요한 경우 사용. (default: totalRowCount)
 *    - render-nodata-message (옵션)  : 렌더링된 html의 목록 데이터가 존재하지 않을 경우 표시할 메세지 지정(render-paging이 지정되어 있을경우만 동작). false로 지정할 경우 메세지 처리 하지 않음.<br>
 *                                      jsonData에 renderNodataMessage 필드값으로 메세지를 지정할 경우 해당 옵션 무시.<br>
 *    - render-nodata-class (옵션)    : 렌더링된 html의 목록 데이터가 존재하지 않을 경우 표시할 메세지영역의 class 지정.(render-paging이 지정되어 있을경우만 동작)<br>
 *                                      jsonData에 renderNodataClass 필드값으로 메세지를 지정할 경우 해당 옵션 무시.<br>
 *    - render-tag(옵션) : 템플릿 지정시 'xmp, script' 태그를 사용하여 원래 html 구조대로 작성한 경우 해당 템플릿을 렌더링시 지정된 tag로 대체하여 생성
 *  1-2. 화면에 지정된 Handlebars 템플릿처리. 템플릿을 화면내에서 반복사용하는 경우 반복사용될 target 영역 tag에 render-template 속성으로 template id 를 지정한다.<br>
 *       template의 render-target속성과 대상의 render-template 속성이 모두 지정된 경우(상호지정) render-template 속성이 우선된다.
 *  2. 화면 input 필드 값 매핑. input 컴포넌트의 최초 '_' 이전의 prefix를 제외한 이후의 이름을 기준으로 데이터를 매핑한다. ex) ipt_inagNo -> data["inagNo"]
 *  3-1. 명시적 데이터 매핑 처리. 'data-ref' 속성값이 지정된 컴포넌트에 데이터를 매핑. data-ref 는 json path 표기법으로 작성
 *    - 넘겨받은 data의 특정 필드 지정 -> data-ref="test"
 *    - 넘겨받은 data의 하위객체 필드 지정 -> data-ref="subVO.test"
 *    - 넘겨받은 data의 Array 값 지정 -> data-ref="subArray[1].test"
 *  3-2. data-format 속성값으로 표시 포멧팅 지정 가능.
 *    - '@'로 시작하는 문자열일 경우 '@'를 제외한 문자열을 함수명으로 간주하여 data를 파라메터로 하여 해당 함수 호출.
 *    - yy|yyyy|MM|dd|HH|mm|ss 가 포함될 경우 날짜 포멧으로 간주. 입력값은 특수문자 제거후 길이에 따라 판단.
 *      (4자리:MMdd, 6자리:yyyyMM, 8자리:yyyyMMdd, 8자리초과:yyyyMMddHHmmss)
 *    - '#'이 포함되는 문자열일 경우 숫자포멧으로 판단.
 *        # : 일반 숫자 3자리 ',' 처리만 수행. 소수점이하 숫자가 존재할경우 소수점은 그대로 반환
 *        #,###{소수부포멧} : 일반 숫자 3자리 ',' 처리만 수행.
 *        0#{소수부포멧} : 0을 포함한 포멧의 자리수보다 넘겨받은 숫자의 자리수가 작을 경우 앞을 0으로 체움
 *        {정수부포멧}.# : 소수부의 #개수만큼 소수점 표시(반올림). #개수보다 소수점 이하 자리수가 짧을경우 값만큼만 자리수 표시
 *        {정수부포멧}.#0 : 소수부의 0을포함한 #개수만큼 소수점 표시(반올림). #개수보다 소수점 이하 자리수가 짧을경우 모자란 자리수만큼 0을 체움
 *    - 'A'가 포함되는 문자열일 경우 문자포멧으로 판단. 앞쪽부터 A로 지정된 문자열을 치환한다. 뒤쪽부터 처리 할 경우 포멧 뒤쪽에 '<'를 추가한다.
 *      ex) AAA-AA-AAAAA, AAA-AAAA-AAAA<
 *  3-3. data-default 속성값으로 기본값 지정 가능. 지정시 format 적용되지 않은 raw 데이터로 지정
 * </pre>
 * @alias 페이지 렌더링 처리
 * @author 김동규
 * @param data {Object} 화면렌더링시 필드값 매핑을 위한 데이터 객체
 * @param renderTarget ?{Array|String} 렌더링할 대상이나 대상영역 ID나 class명을 지정. 지정하지 않을경우 전체 화면 대상으로 처리.
 *                                     class명으로 지정시 앞에 '.'을 붙여서 지정. ex) "rdo_radio1,.radio_box"
 * @param renderExclude ?{Array|String} 렌더링시 제외할 대상 ID나 class명을 지정. 지정시 해당 element 및 해당 element 하위의 컴포넌트를 렌더링 하지 않음.
 *                                      class명으로 지정시 앞에 '.'을 붙여서 지정. ex) "rdo_radio1,.radio_box"
 */
function renderPage(data, renderTarget, renderExclude) {

	data = data || {};

	var __RADIO_CHECKBOX_CHECKER__ = [];

	var _select = function (selector) {
		var jq = __s(renderTarget, selector);
		if (renderExclude.length > 0) {
			jq = jq.not(renderExclude);
		}
		return jq;
	};

	var _format = function(value, format) {

		if (isNull(format)) {
			return value;
		}

		if (format.indexOf("@") == 0) {
			format = format.substring(1);
			if (typeof eval("window." + format) === "function") {
				return executeFunction(format, [value]);
			} else {
				return value;
			}
		} else if (format.indexOf("#") >= 0) {
			return numberFormat(value, format);
		} else if (/(yy|MM|dd|HH|mm|ss)/i.test(format)) {
			return dateFormat(value, format);
		} else if (format.indexOf("A") >= 0) {
			return stringFormat(value, format);
		}
	};

	var _getFieldName = function(c) {
		c = $(c);
		var field = "";
		if (c.is(":radio,:checkbox")) {
			field = c.attr("name");
		} else {
			if (!isNull(c.attr("id"))) {
				field = c.attr("id").replace(/^[^_]+_/, "");
			}
		}
		return field;
	};

	var _setVal = function(c, v) {
		c = $(c);
		if (c.is(":radio")) {
			if (__RADIO_CHECKBOX_CHECKER__.indexOf(c.attr("name")) < 0) {
				_select("[name='" + c.attr("name") + "']").prop("checked", false);
				_select("[name='" + c.attr("name") + "'][value='" + v + "']").prop("checked", true);
				__RADIO_CHECKBOX_CHECKER__.push(c.attr("name"));
			}
		} else if (c.is(":checkbox")) {
			if (__RADIO_CHECKBOX_CHECKER__.indexOf(c.attr("name")) < 0) {
				if (typeof v === "string") {
					v = v.split(",");
				}
				if (!(v instanceof Array)) {
					v = [];
				}
				_select("[name='" + c.attr("name") + "']").each(function() {
					var cbx = $(this);
					cbx.prop("checked", false);	//초기화
					for (var i = 0; i < v.length; i++) {
						if (cbx.val() == (v[i] + "")) {
							cbx.prop("checked", true);
							break;
						}
					}
				});
				__RADIO_CHECKBOX_CHECKER__.push(c.attr("name"));
			}
		} else if (c.is("input,textarea,select")) {
			c.val(v);
		} else {
			c.html(v);
		}
	};

	if (!renderTarget) {
		renderTarget = [];
	} else if (typeof renderTarget === "string") {
		renderTarget = renderTarget.split(/\s*,\s*/);
	} else if (!(renderTarget instanceof Array)) {
		renderTarget = [];
	}
	if (renderTarget.length == 0) {
		renderTarget.push("container");
	}

	if (!renderExclude) {
		renderExclude = [];
	} else if (typeof renderExclude === "string") {
		renderExclude = renderExclude.split(/\s*,\s*/);
	} else if (!(renderExclude instanceof Array)) {
		renderExclude = [];
	}
	//보안입력폼 내부 변수용 입력필드는 처리하지 않음
	renderExclude.push(".nppfs-elements");

	var _temp = "";
	for (var i = 0; i < renderExclude.length; i++) {
		//클래스명으로 지정
		if (/^\./.test(renderExclude[i])) {
			_temp += "," + renderExclude[i];          //제외대상
			_temp += "," + renderExclude[i] + " *";   //제외대상하위
		}
		//ID로 지정
		else {
			_temp += ",#" + renderExclude[i];          //제외대상
			_temp += ",#" + renderExclude[i] + " *";   //제외대상하위
		}
	}
	renderExclude = _temp.substring(1);
	
	var completeTemplate = [];
	
	//1-1. 템플릿 처리(대상에 템플릿id가 지정)
	_select("[render-template]").each(function(i, v) {
		var templateId = $(this).attr("render-template");
		var targetId = $(this).attr("id");
		var template = $("#" + templateId);
		
		Handlebars.setData(targetId, templateId, data);
		
		completeTemplate.push(targetId);
	});
	//1-2. 템플릿 처리(템플릿에 대상id가 지정)
	$("[render-target]").each(function(i, v) {
		var template = $(this);
		var templateId = template.attr("id");
		var targetId = template.attr("render-target");

		if (_select("#" + targetId).length == 0) {
			return;
		}
		//이미 1-1에서 처리했으면 skip
		if (completeTemplate.indexOf(targetId) >= 0) {
			return;
		}
		Handlebars.setData(targetId, templateId, data);
	});

	//2. 입력필드 값 처리
	_select("input:not(:button),textarea,select").not("[data-ref]").each(function(i, v) {
		var c = $(this);
		var field = _getFieldName(c);
		var dataFormat = c.attr("data-format");
		if (isNull(field)) {
			return;
		}
		var defaultValue = nvl(c.attr("data-default"), "");
		if (isNull(data[field])) {
			_setVal(c, defaultValue);
		} else {
			_setVal(c, _format(data[field], dataFormat));
		}
	});

	__RADIO_CHECKBOX_CHECKER__ = [];

	//3. 일반 바인딩 처리
	_select("[data-ref]").each(function(i, v) {
		var c = $(this);
		var dataRef = c.attr("data-ref");
		var dataFormat = c.attr("data-format");
		var defaultValue = nvl(c.attr("data-default"), "");

		if (isNull(dataRef)) {
			return;
		}
		var refArr = dataRef.split(".");
		var value = data;
		for (var i = 0; i < refArr.length; i++) {
			//배열처리
			if (/\[\d+\]$/.test(refArr[i])) {
				var execResult = /^([a-zA-Z0-9]+)\[(\d+)\]$/.exec(refArr[i])
				//1 : KEY, 2 : INDEX
				value = value[execResult[1]][execResult[2]];
			} else {
				value = value[refArr[i]];
			}
			if (isNull(value)) {
				break;
			}
		}
		if (isNull(value)) {
			_setVal(c, defaultValue);
		} else {
			_setVal(c, _format(value, dataFormat));
		}
	});

	// 화면 바디영역 사이즈 늘어날 때 탑버튼/사이드 버튼 위치 확인 위해 임시
	executeFunction("topButton");
	executeFunction("$.fn.asideFixed");
}

/**
 * @alias textarea br태그 처리
 * @param {String} str 변환할 문자열
 * @author 김동규
 */
function setBr(str){
	str = str || "";
	str = replaceAll(str, "\r\n", "<br/>");
	str = replaceAll(str, "\\n", "<br/>");
	str = replaceAll(str, "\n", "<br/>");

	return str;
}
 
/**
 * 화면 객체 선택용 시스템 함수(화면사용자제).
 * @alias 화면 객체 선택
 * @param target {String|Array} element를 찾을 대상ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정. arguments를 1개만 지정할 경우 해당 파라메터를 selector로 취급
 *                              class명으로 지정시 앞에 '.'을 붙여서 지정. ex) "rdo_radio1,.radio_box"
 * @param selector ?{String|Object} jQuery selector
 * @return {Object} jQuery Object
 */
function __s(target, selector) {

	if (arguments.length == 1) {
		selector = target;
		target = [];
	}
	var selectorStr = "";

	if (typeof target === "string") {
		target = target.split(/\s*,\s*/);
	} else if (!(target instanceof Array)) {
		target = [];
	}

	if (target.length > 0) {
		var selectorArr = selector.split(",");
		for (var i = 0; i < target.length; i++) {
			for (var j = 0; j < selectorArr.length; j++) {
				if (/^\./.test(target[i])) {
					//target 자기 자신 처리
					if (selectorArr[j] == target[i]) {
						selectorStr += "," + selectorArr[j];
					} else {
						//태그명이 셀렉터로 지정될 경우를 대비하여 뒤쪽에 target을 추가함. -> tagname.selector
						selectorStr += "," + selectorArr[j] + "" + target[i];
						//하위 element 처리
						selectorStr += "," + target[i] + " " + selectorArr[j];
					}
				} else {
					//target 자기 자신 처리
					if (selectorArr[j] == "#" + target[i]) {
						selectorStr += "," + selectorArr[j];
					} else {
						//태그명이 셀렉터로 지정될 경우를 대비하여 뒤쪽에 target을 추가함. -> tagname#selector
						selectorStr += "," + selectorArr[j] + "#" + target[i];
						//하위 element 처리
						selectorStr += ",#" + target[i] + " " + selectorArr[j];
					}
				}
			}
		}
		selectorStr = selectorStr.substring(1);
	} else {
		selectorStr = selector;
	}

	var jq = $(selectorStr);

	return jq;
}

/**
 * input 메세지가 위치할 부모 element 반환용 시스템 함수(화면사용자제).
 * @alias input 메세지가 위치할 부모 element 반환
 * @param obj {Object} jquery object
 */
function __findInputMessageParent(obj) {

	obj = $(obj);
	var p = obj.parents();
	if (p.filter(".form_special_inp").length > 0) {
		p = p.filter(".form_special_inp");
	} else if (p.filter(".form_in").length > 0) {
		p = p.filter(".form_in");
	} else if (p.filter(".form_row").length > 0) {
		p = p.filter(".form_row");
	} else if (p.filter(".form_list").length > 0) {
		p = p.filter(".form_list");
	} else if (obj.is(":checkbox,:radio")) {
		p = obj.parent().parent();
	} else {
		p = obj.parent();
	}

	return p;
}

/**
 * 화면 input메세지 초기화
 * @alias 화면 input메세지 초기화
 * @param clearTarget ?{String|Array} 체크대상 input ID를 ','로 구분된 문자열이나 문자열 배열로 지정
  */
function clearInputMessage(clearTarget) {

	var jq;
	if (clearTarget) {
		if (typeof clearTarget === "string") {
			clearTarget = clearTarget.split(/\s*,\s*/);
		} else if (!(clearTarget instanceof Array)) {
			clearTarget = [];
		}
		for (var i = 0; i < clearTarget.length; i++) {
			if (!/^\./.test(clearTarget[i])) {
				clearTarget[i] = "#" + clearTarget[i];
			}
		}
		clearTarget = clearTarget.join(",");
		jq = __s(clearTarget);
	} else {
		jq = $(document);
	}

	var _clear = function(_o) {
		_o = $(_o);
		var _id = _o.attr("id");
		//ID가 지정된 메세지 영역은 지우지 않고 숨김
		$(document).find(".error_text:not([id]),.comp_text:not([id])").filter("[for='" + _id + "']").remove();
		$(document).find(".error_text,.comp_text").filter("[for='" + _id + "']").hide();
	}

	_clear(jq);
	jq.find("input,button,textarea,select").each(function() {
		_clear(this);
	});
}

/**
 * input element에 오류메세지 표시 및 포커스 이동처리.
 * @alias input 오류메세지 화면 표시
 * @param {String} compObj 표시대상 input id. 특정 부모영역 아래의 컴포넌트를 지정하기 위하여 '부모ID.컴포넌트ID' 형식으로 지정가능.
 * @param {String} message 표시할 메세지
 * @param ?{Boolean} clearYn input 객체의 값을 초기화 할지 여부(default : true)
 * @param ?{String} target 메세지를 특정 영역에 표시할 경우 ID 지정
 * @param ?{Boolean} focusYn 포커스를 보낼지 여부(default : true)
 */
function showInputErrorMessage(compObj, message, clearYn, showTarget, focusYn) {

	var compObjArr = compObj.split(".");
	if (compObjArr.length == 2) {
		compObj = $("#" + compObjArr[0] + " #" + compObjArr[1]);
	} else {
		compObj = $("#" + compObjArr[0]);
	}
	var p = __findInputMessageParent(compObj);
	var messageArea;

	if (!isNull(showTarget)) {
		messageArea = $("#" + showTarget + ".error_text").attr("for", compObj.attr("id"));
		if (messageArea.length == 0) {
			return;
		}
		if (!isNull(message)) {
			messageArea.html(message);
		}
		messageArea.show();
	} else {
		//큰글씨일 경우
		if ($(".header_mb.big").length) {
			messageArea = $("<p/>").attr("for", compObj.attr("id")).addClass("error_text b").css("display", "none").appendTo(p);
		} else {
			messageArea = $("<p/>").attr("for", compObj.attr("id")).addClass("error_text").css("display", "none").appendTo(p);
		}
		if (!isNull(message)) {
			messageArea.html(message);
			messageArea.show();
		}
	}

	clearYn = getBoolean(clearYn, true);
	focusYn = getBoolean(focusYn, true);

	if (clearYn) {
		if (compObj.is(":radio,:checkbox")) {
			$("[name='" + compObj.attr("name") + "']:checked").prop("checked", false);
		} else {
			compObj.val("");
		}
	}

	if (focusYn) {
		if (compObj.is(":radio,:checkbox")) {
			setFocus($("[name='" + compObj.attr("name") + "']:first"));
		} else {
			setFocus(compObj);
		}
	}
}

/**
 * @alias input 완료메세지 화면 표시
 * @param {String} compObj 표시대상 input id. 특정 부모영역 아래의 컴포넌트를 지정하기 위하여 '부모ID.컴포넌트ID' 형식으로 지정가능.
 * @param {String} message 표시할 메세지.
 * @param ?{String} target 메세지를 특정 영역에 표시할 경우 해당 영역 ID를 지정. <br/>
 *                         해당ID 지정시 message 값이 없으면 해당 영역 show만 수행한다(고정메세지 처리용).
 */
function showInputCompleteMessage(compObj, message, showTarget) {

	var compObjArr = compObj.split(".");
	if (compObjArr.length == 2) {
		compObj = $("#" + compObjArr[0] + " #" + compObjArr[1]);
	} else {
		compObj = $("#" + compObjArr[0]);
	}
	var p = __findInputMessageParent(compObj);

	var messageArea;
	if (!isNull(showTarget)) {
		messageArea = $("#" + showTarget + ".comp_text");
		if (messageArea.length == 0) {
			return;
		}
		if (!isNull(message)) {
			messageArea.html(message);
		}
		messageArea.show();
	} else {
		//큰글씨일 경우
		if ($(".header_mb.big").length) {
			messageArea = $("<p/>").addClass("comp_text b").css("display", "none").appendTo(p);
		} else {
			messageArea = $("<p/>").addClass("comp_text").css("display", "none").appendTo(p);
		}
		if (!isNull(message)) {
			messageArea.html(message);
			messageArea.show();
		}
	}
}

/**
 * 화면 input element의 값을 읽어 json객체로 반환한다. 화면 input element에 <b>skip_readformdata</b> 클래스가 지정되어 있을경우 해당 element는 포함하지 않는다.
 * @alias 화면 input element의 값을 읽어 json객체로 반환한다.
 * @param target {String} input lement를 찾을 대상ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정. (default : container)
 * @param exData ?{Object} 결과 json에 포함하고자 하는 데이터를 세팅
 * @param includeOutput ?{Boolean} diabled, readonly 항목들을 포함할지 여부(default : true)
 */
function readFormData(target, extData, includeOutput) {
	if (typeof target === "string") {
		target = target.split(/\s*,\s*/);
	} else if (!(target instanceof Array)) {
		target = ["container"];
	}

	includeOutput = getBoolean(includeOutput, true);

	var _getFieldName = function(c) {
		c = $(c);
		var field = "";
		if (c.is(":radio,:checkbox")) {
			field = c.attr("name");
		} else {
			if (!isNull(c.attr("id"))) {
				field = c.attr("id").replace(/^[^_]+_/, "");
			}
		}
		return field;
	};

	var _temp = "";
	for (var i = 0; i < target.length; i++) {
		if (/^\./.test(target[i])) {
			_temp += "," + target[i];
		} else {
			_temp += ",#" + target[i];
		}
	}
	target = _temp.substring(1);
	var selector = "";
	var p;
	if (target.length > 0) {
		p = $(target);
	} else {
		p = $(document);
	}

	var result = {};
	var __RADIO_CHECKBOX_CHECKER__ = [];

	//보안키패드 적용 필드는 제외
	var fields = p.find("input:not(:button),select,textarea,[role='textbox']").not("[npkencrypt='on']");
	if (!includeOutput) {
		fields = fields.not("[disabled],[readonly]");
	}
	fields.each(function() {

		var jq = $(this);
		var fieldName = _getFieldName(jq);
		var value;

		if (isNull(fieldName)) {
			return;
		}

		if (jq.is(":radio")) {
			if (__RADIO_CHECKBOX_CHECKER__.indexOf(fieldName) < 0) {
				__RADIO_CHECKBOX_CHECKER__.push(fieldName);
				result[fieldName] = nvl($("[name='" + fieldName + "']:checked").val());
			}
		} else if (jq.is(":checkbox")) {
			if (__RADIO_CHECKBOX_CHECKER__.indexOf(fieldName) < 0) {
				__RADIO_CHECKBOX_CHECKER__.push(fieldName);
				if ($("[name='" + fieldName + "']").length == 1) {
					result[fieldName] = nvl($("[name='" + fieldName + "']:checked").val());
				} else {
					var arr = [];
					$("[name='" + fieldName + "']:checked").each(function(idx, el) {
						arr.push($(el).val());
					});
					result[fieldName] = arr;
				}
			}
		} else if (jq.is("[role='textbox']")) {
			result[fieldName] = trim(nvl(jq.text()));
		} else {
			result[fieldName] = nvl(jq.val());
		}
	});

	if (typeof extData == "object") {
		for (var key in extData) {
			result[key] = extData[key];
		}
	}

	result["curMenuId"] = getBizMenuId();

	return result;
}

/**
 * RD 뷰어 호출
 * @alias RD 뷰어 호출
 * @param reportGubun
 * @param mrdName
 * @param xmlData
 */
function openReportViewer(reportGubun, mrdName, xmlData, reportSubGubun, callback) {

	openLayerPopup("/bin/SC/00/HHSC00000P", "rdViewer", {
		data : {
			reportGubun    : reportGubun,
			reportSubGubun : reportSubGubun,
			mrdName        : mrdName,
			xmlData        : xmlData
		},
		urlParam : {
			reportGubun    : reportGubun,
			reportSubGubun : reportSubGubun,
			mrdName        : mrdName,
			xmlData        : xmlData
		}
	}).then(function() {
		executeFunction(callback);
	});
}


/**
 * RD 뷰어 호출
 * 장기보험 납입증명서 사용용도(useTypeText) 전달하기 위해 생성 22.11.04 
 */
function openReportViewer2(reportGubun, mrdName, xmlData, useTypeText, reportSubGubun, callback) {

	openLayerPopup("/bin/SC/00/HHSC00000P", "rdViewer", {
		data : {
			reportGubun    : reportGubun,
			reportSubGubun : reportSubGubun,
			mrdName        : mrdName,
			xmlData        : xmlData,
			useTypeText   : useTypeText
		},
		urlParam : {
			reportGubun    : reportGubun,
			reportSubGubun : reportSubGubun,
			mrdName        : mrdName,
			xmlData        : xmlData,
			useTypeText   : useTypeText
		}
	}).then(function() {
		executeFunction(callback);
	});
}

/**
 * RD 뷰어 호출3
 * 비대면 담보대출 약정체결일자 전달하기 위해 생성 24.02.23 
 */

function openReportViewer3(reportGubun, mrdName, xmlData, contDate, reportSubGubun, callback) {

	openLayerPopup("/bin/SC/00/HHSC00000P", "rdViewer", {
		data : {
			reportGubun    : reportGubun,
			reportSubGubun : reportSubGubun,
			mrdName        : mrdName,
			xmlData        : xmlData,
			contDate   : contDate
		},
		urlParam : {
			reportGubun    : reportGubun,
			reportSubGubun : reportSubGubun,
			mrdName        : mrdName,
			xmlData        : xmlData,
			contDate   : contDate
		}
	}).then(function() {
		executeFunction(callback);
	});
}

/**
 * @alias PDF 파일 오픈
 * @param filePath 파일경로
 * @param edmsYn EDMS 파일여부. true로 지정할 경우 임시NAS에서 파일 찾음
 */
function goPdfFileView(filePath, fileOrgNm, edmsYn) {
	if (fileOrgNm == "_self") {
		fileOrgNm = null;
	}
	doBizFileDownload(filePath, fileOrgNm, "Y", edmsYn);
}

/**
 * @alias 파일 다운로드
 * @param filePath {String} 파일경로
 * @param fileOrgNm ?{String} 파일 원본명. 지정하지 않을 경우 파일 경로의 마지막 / 이후를 파일명으로 지정
 * @param preview {String} 파일을 브라우저에 바로 볼지 여부. Y로지정할경우 새창에서 미리보기(이미지/PDF등), N으로 지정할경우 다운로드(default:N)
 * @param edmsYn EDMS 파일여부. true로 지정할 경우 임시NAS에서 파일 찾음
 */
function doBizFileDownload(filePath, fileOrgNm, preview, edmsYn) {

	if (isNull(filePath)) {
		if (isEngSite()) {
			alertInfo("File not found.");
		} else {
			alertInfo("다운로드할 파일이 없습니다.");
		}
		return;
	}

	var type     = "download";
	var isPdf    = /\.pdf$/i.test(filePath);
	//var isEnabledIOSAppPreview = /\.(pdf|docx?|xll|xlsx?|pptx?)/.test(filePath);	//IOS 앱 미리보기 가능여부
	//preview가 Y면 미리보기, preview 옵션을 지정하지 않았을때 pdf는 항상 미리보기로 열림
	if (preview == "Y" || (isNull(preview) && isPdf)) {
		type = "preview";
	}

	var url = getRestDownloadUrl(type, filePath, fileOrgNm, true, edmsYn);

	//안드로이드 app 다운로드 - IFRAME 링크
	//안드로이드 app 미리보기 - PDF만 가능
	//안드로이드 web 다운로드 - IFRAME 링크
	//안드로이드 web 미리보기 - 새창 링크
	//IOS app 다운로드 - IFRAME 링크
	//IOS app 미리보기 - PDF 만가능
	//IOS web 다운로드 - IFRAME 링크
	//IOS web 미리보기 - 새창 링크
	//PC 다운로드 - IFRAME 링크
	//PC 미리보기 - 새창 링크

	if (ENV_INFO.isIOSApp) {
		if (!isPdf) {
			alertInfo("iOS 특성 상 앱에서는 다운로드받은 파일을 바로 확인하실 수 없습니다.<br> PC웹/모바일웹에서 다운로드 받아 확인해 주세요.");
			return;
		}
	}

	var iframTagetId   = "_iframDown";
	var downloadFormId = "_downloadForm";

	$("#" + downloadFormId).remove();
	var _form = document.createElement("form");
	_form.id     = "_downloadForm";
	_form.method = "POST";
	_form.action = url;
	$('body').append(_form);
	
	//alert(filePath + "," + preview + "," + ENV_INFO.isIOSApp + "," + isPdf + ", " + type);

	//안드로이드앱 PDF 파일 미리보기일 경우 NATIVE 기능 호출
	if (ENV_INFO.isAndroidApp && isPdf && type == "preview") {
		callNative("showDocument", {url : url, format : "pdf"});
		return;
	} 
	//IOS 앱 미리보기일 경우 NATIVE 기능 호출
	else if (ENV_INFO.isIOSApp && isPdf && type == "preview") {
		//alert("ios openURL :: " + url);
		callNative("openURL", {url : url});
		return;
	}

	if (ENV_INFO.isApp) {
		$("#" + iframTagetId).remove();
		var _iframe = document.createElement("iframe");
		_iframe.id     = iframTagetId;
		_iframe.name   = iframTagetId;
		_iframe.width  = 0;
		_iframe.height = 0;
		$('body').append(_iframe);

		_form.target = iframTagetId;
	} else {
		_form.target = "_blank";
	}

	_form.submit();
}

/**
 * REST 방식의 다운로드를 사용하기 위한 URL 생성<br>
 * [형식]<br>
 * 0,1 : 일반 파일용<br>
 * 2,3 : EDMS 파일용<br>
 * -download(원본파일명지정)   : /FileActionServlet/download/(1|3)/{파일경로}/{확장자포함한물리파일명}/{확장자포함원본파일명}<br>
 * -preview(원본파일명지정)    : /FileActionServlet/preview/(1|3)/{파일경로}/{확장자포함한물리파일명}/{확장자포함원본파일명}<br>
 * -download(원본파일명미지정) : /FileActionServlet/download/(0|2)/{파일경로}/{확장자포함한물리파일명}<br>
 * -preview(원본파일명미지정)  : /FileActionServlet/preview/(0|2)/{파일경로}/{확장자포함한물리파일명}<br>
 * -thumbnail                  : /FileActionServlet/thumbnail/(0|2)/{파일경로}/{확장자포함한물리파일명}<br>
 * -origin                     : /FileActionServlet/origin/(0|2)/{파일경로}/{확장자포함한물리파일명}<br>
 * -video                      : /FileActionServlet/video/(0|2)/{파일경로}/{확장자포함한물리파일명}<br>
 * @alias REST 방식의 다운로드를 사용하기 위한 URL 생성
 * @param type download|preview|thumbnail|origin|video
 * @param filePath
 * @param originalFileNm
 * @param includeDomain 도메인 포함여부
 * @param edmsYn EDMS여부(임시폴더 경로에서 파일 가져옴), true로 지정할경우 originalFileNm 옵션은 무시
 * @return
 */
function getRestDownloadUrl(type, filePath, originalFileNm, includeDomain, edmsYn) {

	var url = "";
	
	if (getBoolean(includeDomain)) {
		if (ENV_INFO.isLocal) {
			//url = getDomainUrl(getDomainType(), "DEV");
			url = "http://" + getDomainUrl(getDomainType());
		} else {
			url = "https://" + getDomainUrl(getDomainType());
		}
	}

	url += "/FileActionServlet/" + type;

	//originalFileNm = encodeURIComponent(originalFileNm);
	//download|preview 타입일때만 원본파일지정가능
	var urlType = ["0", "1"];	//["원본파일미지정코드", "원본파일지정코드"]
	if (getBoolean(edmsYn)) {
		urlType = ["2", "3"];	//["EDMS-원본파일미지정코드", "EDMS-원본파일지정코드"]
	}
	if (equalsOr(type, "download|preview") && !isNull(originalFileNm)) {
		url += "/" + urlType[1];
		url += (filePath.charAt(0) == '/') ? filePath : "/" + filePath;
		url += "/" + originalFileNm;
	} else {
		url += "/" + urlType[0];
		url += (filePath.charAt(0) == "/") ? filePath : "/" + filePath;
	}

	//파일명의 + 가 ' '(공백)으로 처리되어 파일을 찾지못하는 경우가 발생해 화면에서 +를 이중으로 encode
	url = url.replace(/\+/g, "%2B");
	
	return url;
}

/**
 * @alias 현재 메뉴ID 반환
 */
function getBizMenuId() {
	var menuId = getMenuId() || getParentMenuId();

	if (isNull(menuId)) {
		menuId = (getUiId() || "").substring(0, 6);
	}

	return menuId;
}

/**
 * @alias 체크박스 단독체크만 가능하도록 설정
 * @param target {String|Array} checkbox element를 찾을 대상ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정. (default : container)
 * @param exclude {String|Array} 제외할 대상의 ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정.
 */
function setCheckboxExclude(target, exclude) {

	if (isNull(target) || (typeof target !== "string" && !(target instanceof Array))) {
		return;
	}

	if (typeof target === "string") {
		target = target.split(/\s*,\s*/);
	}

	if (typeof exclude === "string") {
		exclude = exclude.split(/\s*,\s*/);
	} else if (!(exclude instanceof Array)) {
		exclude = [];
	}

	var checkList = __s(target, ":checkbox");
	if (exclude && exclude.length > 0) {
		var excludeList = __s(exclude, ":checkbox");
		checkList =checkList.not(excludeList);
	}

	checkList.each(function() {
		var $this = $(this);

		$this.on("change", function() {
			if ($this.prop("checked")) {
				checkList.not($this).prop("checked", false);
			}
		});
	});
}

/**
 * 화면 input disabled/enabled 처리
 * @alias 화면 input disabled/enabled 처리
 * @param target {String|Array} input lement를 찾을 대상ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정. (default : container)
 * @param disabled {Boolean} disabled 여부
 * @param exclude {String|Array} 제외할 대상의 ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정.
 */
function setInputDisabled(target, disabled, exclude) {

	disabled = getBoolean(disabled, true);

	if (typeof target === "string") {
		target = target.split(/\s*,\s*/);
	} else if (!(target instanceof Array)) {
		target = ["container"];
	}

	if (typeof exclude === "string") {
		exclude = exclude.split(/\s*,\s*/);
	} else if (!(exclude instanceof Array)) {
		exclude = [];
	}

	var inputList = __s(target, "input:not([type='hidden']),:button,select,textarea");
	if (exclude && exclude.length > 0) {
		var excludeList = __s(exclude, "input,:button,select,textarea");
		inputList =inputList.not(excludeList);
	}

	inputList.each(function() {
		var $this = $(this);
		$this.prop("disabled", disabled);
	});
}

/**
 * 화면 input 데이터 초기화<br>
 * 1. forced 를 true로 지정할 경우 radio, checkbox는 전체 체크해제, input, select, textarea, [role='textbox'] 필드값 ""으로 세팅<br>
 * 2. forced 를 false로 지정하거나 지정하지 않을 경우 radio, checkbox는 checked가 지정된 항목을 checked 상태로 세팅, 없을경우 전체 체크해제, <br>
 * input, select, textarea, [role='textbox'] 필드는 data-default 속성이 지정되어 있을 경우 해당 값을 세팅하고 없을경우 ""으로 세팅<br>
 * 3. button은 forced 값과 상관없이 data-default 속성이 지정되어 있을 경우 해당 값을 버튼 label로 세팅하고 없을경우 동작하지 않음.
 * @alias 화면 input 데이터 초기화
 * @param target {String|Array} input lement를 찾을 대상ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정. (default : container)
 * @param forced {Boolean} 강제 초기화 여부
 * @param exclude {String|Array} 제외할 대상의 ID나 class명을 ','로 구분된 문자열이나 문자열 배열로 지정.
 */
function initInputField(target, forced, exclude) {

	forced = getBoolean(forced, false);

	if (typeof target === "string") {
		target = target.split(/\s*,\s*/);
	} else if (!(target instanceof Array)) {
		target = ["container"];
	}

	if (typeof exclude === "string") {
		exclude = exclude.split(/\s*,\s*/);
	} else if (!(exclude instanceof Array)) {
		exclude = [];
	}
	//보안입력폼 내부 변수용 입력필드는 처리하지 않음
	exclude.push(".nppfs-elements");

	var inputList = __s(target, "input,:button,select,textarea,[role='textbox']");
	if (exclude && exclude.length > 0) {
		var excludeList = __s(exclude, "input,:button,select,textarea,[role='textbox']");
		inputList =inputList.not(excludeList);
	}

	inputList.each(function() {
		var $this = $(this);

		if ($this.is(":button")) {
			if ($this.is("[data-default]")) {
				var defaultValue = nvl($this.attr("data-default"), "");
				if ($this.is("button")) {
					if ($this.find("span").length > 0) {
						$this.find("span").html(defaultValue);
					} else {
						$this.html(defaultValue);
					}
				} else {
					$this.val(defaultValue);
				}
			}
		} else if (!$this.is("input,select,textarea")) {	//role이 textbox로 설정된 span, div 등 처리
			if (forced) {
				$this.html("");
			} else {
				if ($this.is("[data-default]")) {
					var defaultValue = nvl($this.attr("data-default"), "");
					$this.html(defaultValue);
				} else {
					$this.html("");
				}
			}
		} else {
			if (forced) {
				if ($this.is(":checkbox,:radio")) {
					$this.prop("checked", false);
				} else {
					$this.val("");
				}
			} else {
				if ($this.is(":checkbox,:radio")) {
					if ($this.is("[checked]")) {
						$this.prop("checked", true);
					} else {
						$this.prop("checked", false);
					}
				} else {
					if ($this.is("[data-default]")) {
						var defaultValue = nvl($this.attr("data-default"), "");
						$this.val(defaultValue);
					} else {
						$this.val("");
					}
				}
			}
		}
	});
}

/**
 * @alias STEP 데이터 조회
 * @param defaultData ?{Object} STEP 데이터 조회시 세팅할 초기값 지정. 지정된 필드의 조회값이 없는경우 default로 지정된 값으로 세팅된다.
 * @param callback ?{String | Function} STEP 데이터 조회 후 실행할 callback 함수 지정. 파라메터로 STEP 데이터, viewName을 받는다. callback을 지정하지 않을경우 renderPage 함수를 호출.
 * @param include ?{Array|String} 결과에 포함할 Map, List 형태의 데이터 명을 배열이나 ','로 구분된 문자열로 지정한다. 지정하지 않으면 기본적으로 값 형태의 결과만 내려옴.
 * @param checkSession {Boolean} 세션 체크 여부(default : true)
 * @param useUivo {Boolean} uivo.ui 에 결과 stepVO 값을 세팅할지 여부.(default:true). 팝업등에서 부모창의 uivo.ui 값이 대체되지 않으려면 false로 세팅한다.
 */
function readStepData(defaultData, callback, include, checkSession, useUivo) {

	if (!include) {
		include = "";
	} else if (typeof include === "string") {
		include = include.split(/\s*,\s*/);
		include = include.join(",");
	} else if (include instanceof Array) {
		include = include.join(",");
	} else {
		include = "";
	}

	checkSession = getBoolean(checkSession, true);
	useUivo      = getBoolean(useUivo, true);

	var menuId = getBizMenuId();
	var stepParam = {};
	stepParam.stepId       = menuId;
	stepParam.include      = include;
	stepParam.checkSession = checkSession;
	if (!defaultData) {
		defaultData = {};
	}

	doRequest("HHZZ0001M01S", stepParam, {responseFunction : dummyFunction}).then(function(res) {
		if (exceptionCheck()) {
			return;
		}

		if (useUivo) {
			if (!uivo.ui) {
				uivo.ui = {};
			}
			mergeJSON(uivo.ui, res.data.stepVO);
			mergeJSON(uivo.ui, defaultData, "default");
		} else {
			mergeJSON(res.data.stepVO, defaultData, "default");
		}

		if (callback) {
			executeFunction(callback, [res.data.stepVO, res.data.viewName]);
		} else {
			renderPage(uivo.ui);
		}
	});
}

/**
 * 화면 데이터를 서버 세션에 저장<br>
 * 데이터 서버 세션 저장시 input element의 <b>updata-masking</b> 속성으로 세션데이터 마스킹 처리를 수행한다. 마스킹 타입은 maskMap 파라메터 설명 참조.<br>
 * 이후 화면 조회시에는 마스킹된 데이터만 조회되며 원본값은 서버에서만 지정된 방식으로 사용가능.<br>
 * paramData의 maskMap 으로도 서버 마스킹옵션 지정가능.
 * @alias 화면 데이터를 서버 세션에 저장
 * @param paramData {Object} STEP 데이터 저장용 param 세팅<br/>
 *  - stepId {String} 임의로 사용할 stepId를 지정. 지정하지 않을 경우 default로 메뉴 ID를 사용한다.
 *  - keyMap {Object} 서버의 STEP 데이터 검증시 사용할 JSON 형태의 keyMap 지정<br>
 *  - maskMap {Object} 서버 마스킹을 수행할 필드와 아래 기술된 마스킹 타입을 JSON형태로 지정 ex) {inagNo : "INAG_NO"}<br>
 *    NAME : 이름<br>
 *    REG_NO : 주민번호<br>
 *    DVG_LIC_NO : 운전면허번호<br>
 *    PSPT_NO : 여권번호<br>
 *    TEL_NO : 전화번호(휴대폰번호)<br>
 *    ADDR : 주소<br>
 *    EMAIL : 이메일<br>
 *    ACT_NO : 계좌번호<br>
 *    CRCD_NO : 신용카드번호<br>
 *    INAG_NO : 계약번호<br>
 *    AUTO_NO : 자동차번호<br>
 *    FULL : 전체 마스킹<br>
 * @param callback {Function} 세션데이터 write 후 실행할 콜백
 * @param checkSession {Boolean} 세션체크 여부(default : true)
 */
function writeStepData(paramData, callback, checkSession) {

	//보안필드 데이터 전송 후 일반 필드 데이터 전송
	writeSecureStepData(null, null, checkSession).then(function() {

		var formData = readFormData();

		if (!paramData) {
			paramData = {};
		}

		checkSession = getBoolean(checkSession, true);

		var menuId   = getBizMenuId();
		var stepId   = menuId;
		var viewName = "";
		if (!isNull(paramData.stepId)) {
			stepId = paramData.stepId;
		}
		if (!isNull(paramData.viewName)) {
			viewName = paramData.viewName;
		}
		var keyMap = {}
		if (paramData.keyMap) {
			keyMap = paramData.keyMap;
			delete paramData.keyMap;
		}

		//화면 입력값과 파라메터 합침
		mergeJSON(formData, paramData);

		var _getFieldName = function(c) {
			c = $(c);
			var field = "";
			if (c.is(":radio,:checkbox")) {
				field = c.attr("name");
			} else {
				if (!isNull(c.attr("id"))) {
					field = c.attr("id").replace(/^[^_]+_/, "");
				}
			}
			return field;
		};

		var maskMap = {};
		//서버마스킹 옵션 처리
		$("[updata-masking]").each(function(el) {
			var $this = $(this);
			var fieldNm = _getFieldName($this);
			var type = $this.attr("updata-masking");
			if (!isNull(fieldNm) && !isNull(type)) {
				maskMap[fieldNm] = type;
			}
		});


		var stepParam = {};
		stepParam.stepId       = stepId;
		stepParam.viewName     = viewName;
		stepParam.checkSession = checkSession;
		stepParam.keyMap       = keyMap;
		stepParam.maskMap      = maskMap;
		stepParam.stepVO       = formData;

		doRequest("HHZZ0001M02U", stepParam, {responseFunction : dummyFunction, isIndicator : false}).then(function(res) {
			if (exceptionCheck()) {
				return;
			}
			executeFunction(callback);
		});
	});
}

/**
 * 보안입력필드 form 데이터를 서버 세션에 저장<br>
 * 화면에 존재하는 모든 보안입력 form을 순차적으로 서버에 전송한다.<br>
 * form이 보이지 않는 상태일 때는 입력필드로 취급하지 않는다(서버 미전송).<br>
 * form에 <b>secure-inde='true'</b> 속성을 지정할 경우 화면 별도처리로 취급하여 전송제외.<br>
 * 화면에 입력시 <b>BizSecureFieldType.java</b> 에 지정된 필드만 세션에 저장 가능하므로 추가 입력필드가 필요할 경우 해당 java 파일도 수정 필요<br>
 * 화면에 동일 필드를 가지는 보안입력form이 여러개 존재할 경우 form 마다 <b>clsKey</b>값을 다르게 지정하여 서버에 별도이름으로 저장되게 지정가능.
 * <xmp style="padding:0; margin:0;">
 * ex)
 *   <form id ="secureForm">
 *    	<input type="hidden" name="clsKey" value="AA">
 *    	<input type="password" name="actNo">
 *   </form>
 *   이경우 서버에는 actNo_AA로 저장된다.
 *   화면내에 동일 name의 보안입력필드가 2개이상 있으면 구분을위해 미리 clsKey를 붙여서 필드명을 생성해야함(키보드보안이 화면내 동일 name이 있으면 정상동작 안함)
 * </xmp>
 * @alias 보안입력필드 form 데이터를 서버 세션에 저장. 전체 화면 대상으로 콜백을 지정할 경우에는 target 위치에 callback 함수만 지정하여 하나의 파라메터로 호출 가능.
 * @param target {String|Array} 서버에 전송할 보안입력 form id를 ','로 구분된 문자열이나 배열로 세팅. 세팅하지 않을 경우 화면에 존재하는 전체 보안입력 form을 서버에 전송.
 * @param callback {Function|String} 보안입력 form 서버 전송후 실행할 callback함수 지정
 * @param checkSession {Boolean} 세션체크 여부(default : true)
 * @returns
 */
function writeSecureStepData(target, callback, checkSession) {

	var promise = Promise.resolve();

	if (isNull(target)) {
		target = [];
	} else if (typeof target === "function") {
		callback = target;
		target = [];
	} else if (typeof target === "string") {
		target = target.split(/\s*,\s*/);
	} else if (!(target instanceof Array)) {
		target = [];
	}

	var formList;

	if (target.length == 0) {
		//전체 form 대상일 경우 별도 전송 수행 form(secure-inde='true')은 제외
		formList = __s(["container"], "form:has([npkencrypt='on']):visible:not([secure-inde='true'])");
	} else {
		formList = __s(target, "form:has([npkencrypt='on']):visible");
	}

	formList.each(function(k, v) {
		promise = promise.then(function() {
			var stepParam = {};
			stepParam["curMenuId"]    = getBizMenuId();
			stepParam["checkSession"] = checkSession;

			var formObj = $(v);
			var formData = npPfsCtrl.toJson(formObj.attr("id"));

			var clsKey = formData.clsKey;
			var testExp = new RegExp("_" + clsKey + "$");
			if (!isNull(clsKey)) {
				for (var key in formData) {
					//clsKey값으로 끝나는 필드가 있는 경우 화면내 name 중복을 피하기 위해서(보안키패드 적용시 다른 form이더라도 name 중복 허용안함) 명시적으로 clsKey를 포함하여 name값을 지정한것으로 판단
					//이경우 원본 필드명으로 암호화 적용된 값들을 세팅하여 서버에서 처리 가능하도록 함
					if (testExp.test(key)) {
						var newKey = key.replace(testExp, "");
						stepParam[newKey]             = formData[key];
						stepParam[newKey + "__E2E__"] = formData[key + "__E2E__"];
						stepParam["__KI_" + newKey]   = formData["__KI_" + key];
					}
				}
			}

			return doRequestByNOS("HHZZ0001M05U", formObj.attr("id"), stepParam, {responseFunction : dummyFunction, isIndicator : false}).then(function(res) {
				if (exceptionCheck()) {
					return Promise.reject(false);
				}
			});
		});
	});
	if (callback) {
		promise = promise.then(function() {
			executeFunction(callback);
		});
	}
	return promise;
}

/**
 * 다음STEP 이동전 화면 데이터를 서버 세션에 저장후 다음페이지 이동<br>
 * 데이터 서버 세션 저장시 input element의 <b>updata-masking</b> 속성으로 세션데이터 마스킹 처리를 수행한다. 마스킹 타입은 maskMap 파라메터 설명 참조.<br>
 * 이후 화면 조회시에는 마스킹된 데이터만 조회되며 원본값은 서버에서만 지정된 방식으로 사용가능.<br>
 * paramData의 maskMap 으로도 서버 마스킹옵션 지정가능.
 * @alias 다음STEP 이동 처리
 * @param path {String} 다음페이지 path
 * @param paramData {Object} 페이지 이동시 사용할 goStep 함수용 param 및 STEP 데이터 저장용 param 세팅<br/>
 *  - stepId {String} 임의로 사용할 stepId를 지정. 지정하지 않을 경우 default로 메뉴 ID를 사용한다.
 *  - keyMap {Object} 서버의 STEP 데이터 검증시 사용할 JSON 형태의 keyMap 지정<br>
 *  - maskMap {Object} 서버 마스킹을 수행할 필드와 아래 기술된 마스킹 타입을 JSON형태로 지정 ex) {inagNo : "INAG_NO"}<br>
 *    NAME : 이름<br>
 *    REG_NO : 주민번호<br>
 *    DVG_LIC_NO : 운전면허번호<br>
 *    PSPT_NO : 여권번호<br>
 *    TEL_NO : 전화번호(휴대폰번호)<br>
 *    ADDR : 주소<br>
 *    EMAIL : 이메일<br>
 *    ACT_NO : 계좌번호<br>
 *    CRCD_NO : 신용카드번호<br>
 *    INAG_NO : 계약번호<br>
 *    AUTO_NO : 자동차번호<br>
 *    FULL : 전체 마스킹<br>
 * @param checkSession {Boolean} 세션체크 여부(default : true)
 */
function goNextStepView(path, paramData, checkSession) {
	if (!paramData) {
		paramData = {};
	}
	paramData.viewName  = path;

	checkSession = getBoolean(checkSession, true);

	writeStepData(paramData, function() {
		paramData.curMenuId = getBizMenuId();
		goStep(path, paramData);
	}, checkSession);
}

/**
 * 마지막 STEP(결과페이지) 이동처리를 수행한다.<br>
 * 화면 처리와 동시에 결과로 넘어가는 케이스가 아닌 화면에서 ajax 처리 완료 후 결과페이지로 넘어갈때 사용.
 * @alias 마지막 STEP 이동 처리
 * @param path {String} 결과페이지 path
 * @param paramData {Object} 페이지 이동시 사용할 goStep 함수용 param
 * @param include ?{Array|String} 결과에 포함할 Map, List 형태의 데이터 명을 배열이나 ','로 구분된 문자열로 지정한다. 지정하지 않으면 기본적으로 값 형태의 결과만 내려옴.
 * @param checkSession {Boolean} 세션체크 여부(default : true)
 * @param clearSession {Boolean} 임시세션일 경우 해당 세션을 초기화 할지 여부(default : true)
 */
function goFinalStepView(path, paramData, include, checkSession, clearSession) {

	if (!paramData) {
		paramData = {};
	}

	if (!include) {
		include = "";
	} else if (typeof include === "string") {
		include = include.split(/\s*,\s*/);
		include = include.join(",");
	} else if (include instanceof Array) {
		include = include.join(",");
	} else {
		include = "";
	}

	checkSession = getBoolean(checkSession, true);
	clearSession = getBoolean(clearSession, true);

	var menuId = getBizMenuId();
	var stepId = menuId;
	if (!isNull(paramData.stepId)) {
		stepId = paramData.stepId;
	}

	paramData.stepId       = stepId;
	paramData.tranId       = "HHZZ0001M04S";
	paramData.include      = include;
	paramData.checkSession = checkSession;
	paramData.clearSession = clearSession;

	goStep(path, paramData);
}

/**
 * 다음STEP 이동전 화면 데이터를 서버 세션에 저장후 다음페이지 이동
 * @alias 다음STEP 이동 처리
 * @param path {String} 이전페이지 path
 * @param paramData {Object} 페이지 이동시 사용할 goStep 함수용 param
 * @param checkSession {Boolean} 세션체크 여부(default : true)
 */
function goPrevStepView(path, paramData, checkSession, confirmYn) {

	if (isNull(path)) {
		alertInfo("이전페이지가 없습니다.");
	}

	confirmYn = getBoolean(confirmYn, true);

	var afterFunction = function() {
		if (!paramData) {
			paramData = {};
		}

		checkSession = getBoolean(checkSession, true);

		var menuId = getBizMenuId();
		var stepId = menuId;
		if (!isNull(paramData.stepId)) {
			stepId = paramData.stepId;
		}

		var formData = readFormData(null, null, false);
		var stepParam = {};
		stepParam.stepId       = stepId;
		stepParam.viewName     = path;
		stepParam.checkSession = checkSession;
		stepParam.stepVO       = formData;

		doRequest("HHZZ0001M03U", stepParam, {responseFunction : dummyFunction, isIndicator : false}).then(function(res) {
			if (exceptionCheck()) {
				return;
			}
			paramData.curMenuId = menuId;
			paramData.movePrevYn = "Y";
			goStep(path, paramData);
		});
	}

	if (confirmYn) {
		confirmInfo("이동하시면 다시 입력하셔야 합니다.<br>이동하시겠습니까?", function(yn) {
			if (yn == "Y") {
				afterFunction();
			}
		});
	} else {
		afterFunction();
	}
}

/**
 * @alias JSON 객체 병합처리
 * @param target {Object} 합쳐질 JSON 객체
 * @param source {Object} target에 병합할 JSON 객체
 * @param emptyOverride {Boolean|String} source의 비어있는 필드를 덮어쓸지 여부.
 *        - true :  source의 전체 필드를 덮어쓴다.<br>
 *        - false : source의 비어있는 필드는 병합하지 않는다. (default)<br>
 *        - "default" : target의 비어있는 필드만 덮어쓴다.<br>
 */
function mergeJSON(target, source, emptyOverride) {

	if (!target) {
		target = {};
	}
	if (!source) {
		return target;
	}
	var sourceCopy = JSON.parse(JSON.stringify(source));

	var _clearEmptyRecursive = function(obj) {

		if (obj instanceof Array) {
			for (var i = 0; i < obj.length; i++) {
				_clearEmptyRecursive(obj[i]);
			}
		} else if (typeof obj === "object") {
			var keyArr = Object.keys(obj);
			for (var i = 0; i < keyArr.length; i++) {
				if (obj[keyArr[i]] === undefined || obj[keyArr[i]] === null || obj[keyArr[i]] === "") {
					delete obj[keyArr[i]];
				} else if (obj[keyArr[i]] instanceof Array || typeof obj[keyArr[i]] === "object") {
					_clearEmptyRecursive(obj[keyArr[i]]);
				}
			}
		} else {
			return;
		}
	}

	if (emptyOverride === false) {
		_clearEmptyRecursive(sourceCopy);
	} else if (emptyOverride === "default") {
		var targetCopy = JSON.parse(JSON.stringify(target));
		_clearEmptyRecursive(targetCopy);
		jQuery.extend(sourceCopy, targetCopy);
	}

	return jQuery.extend(target, sourceCopy);
}

/**
 * 본인인증 후 서비스 호출
 * @alias 본인인증 후 서비스 호출
 * @param tranId doRequst tranId
 * @param reqData doRequst reqData
 * @param options doRequest options
 * @param authOptions {Object} 본인인증을 호출하기 위한 옵션값.<br>
 * <ul>
 * 	<li>signType {String|Array} 본인인증수단(default: 'default')</li>
 * 	<li>makeNonLoginSessionYn {String} 비회원세션생성여부(default: 'N')</li>
 *  <li>regNo1 {String} 사전세팅을 위한 주민번호앞자리</li>
 *  <li>regNo2 {String} 사전세팅을 위한 주민번호뒷자리</li>
 *  <li>custNm {String} 사전세팅을 위한 이름</li>
 * </ul>
 */
function doSelfAuthRequest(tranId, reqData, options, authOptions) {
	
	// var defaultSignType = ["pin","kakaopay","naver","authCert","finCert","mobileCert"];	// 인증수단 요청목록
	var defaultSignType = ["pin","kakao","naver","authCert","finCert","mobileCert"];	// 인증수단 요청목록
	// var defaultSignType = ["pin","kakao","naver","authCert","finCert","mobileCert", "kakaoBank", "tossBank"];	// 인증수단 요청목록
	
	var signType = null;
	var makeNonLoginSessionYn = "N";
	var regNo1 = "", regNo2 = "", custNm = "", mpNo1 = "", mpNo23 = "";
	var ignoreLoginCheckYn = "Y";
	
	if (authOptions) {
		signType  = authOptions.signType;
		regNo1    = getStr(authOptions.regNo1, "");
		regNo2    = getStr(authOptions.regNo2, "");
		custNm    = getStr(authOptions.custNm, "");
		mpNo1     = getStr(authOptions.mpNo1, "");
		mpNo23    = getStr(authOptions.mpNo23, "");
		makeNonLoginSessionYn = getStr(authOptions.makeNonLoginSessionYn, "N");
		ignoreLoginCheckYn = getStr(authOptions.ignoreLoginCheckYn, "Y");	// 로그인 인증수단 체크안함여부(Y:체크하지 않음)
	}
	if (isNull(signType) || signType == "default") {
		signType  = defaultSignType;
	}

	if (!reqData) {
		reqData = {};
	}

	var data = {
		tbsData	: "",						// 서명원문
		reqCat  : "99",						// 요청구분코드
		regNo1  : regNo1,
		regNo2  : regNo2,
		custNm  : custNm,
		mpNo1   : mpNo1,
		mpNo23  : mpNo23,
		ignoreLoginCheckYn    : ignoreLoginCheckYn, 	// 본인인증시는 로그인 인증수단 체크하지 않음(변경가능 202309)
		makeNonLoginSessionYn : makeNonLoginSessionYn	// 비회원세션생성여부
	};

	var callback = function(res) {
		if (res.sucYn == "Y") {
			reqData.certReqType = "SA";
			reqData.certToken   = res.token;
			doRequest(tranId, reqData, options);
		} else {
			alertInfo("인증이 실패하였습니다.");
		}
	};

	//로컬일때는 서명 생략
	if (false && isLocal()) {

		alertInfo("로컬 본인인증 SKIP!!", function() {
			var r = new String(new Date().getTime());
			r = r.substring(r.length - 6);

			callback({
				sucYn : "Y",
				token : r
			});
		});
	} else {
		//전자서명 팝업 호출
		openSelfAuthPopup(signType, data, callback);
	}
}



/**
 * KCB 본인인증 후 서비스 호출
 * @alias 본인인증 후 서비스 호출
 * @param tranId doRequst tranId
 * @param reqData doRequst reqData
 * @param options doRequest options
 * @param authOptions {Object} 본인인증을 호출하기 위한 옵션값.<br>
 * <ul>
 * 	<li>signType {String|Array} 본인인증수단(default: 'default')</li>
 * 	<li>makeNonLoginSessionYn {String} 비회원세션생성여부(default: 'N')</li>
 *  <li>regNo1 {String} 사전세팅을 위한 주민번호앞자리</li>
 *  <li>regNo2 {String} 사전세팅을 위한 주민번호뒷자리</li>
 *  <li>custNm {String} 사전세팅을 위한 이름</li>
 * </ul>
 */
function doMultiSelfAuthRequest(resTranId, reqData, options, authOptions) {

	var defaultSignType = ["kakao","mobileCert"];	// 인증수단 요청목록
	var signType = null;
	var makeNonLoginSessionYn = "N";
	var regNo1 = "", regNo2 = "", custNm = "", mpNo1 = "", mpNo23 = "";
	var ignoreLoginCheckYn = "Y";
	var kcbType = "", mobileFirstOpenAuth = "";
	
	if (authOptions) {
		signType  = authOptions.signType;
		regNo1    = getStr(authOptions.regNo1, "");
		regNo2    = getStr(authOptions.regNo2, "");
		custNm    = getStr(authOptions.custNm, "");
		mpNo1     = getStr(authOptions.mpNo1, "");
		mpNo23    = getStr(authOptions.mpNo23, "");
		makeNonLoginSessionYn = getStr(authOptions.makeNonLoginSessionYn, "N");
		ignoreLoginCheckYn = getStr(authOptions.ignoreLoginCheckYn, "Y");	// 로그인 인증수단 체크안함여부(Y:체크하지 않음)
		kcbType    = getStr(authOptions.kcbType, "");
		mobileFirstOpenAuth = getStr(authOptions.mobileFirstOpenAuth, "mobileCert");
	}
	if (isNull(signType) || signType == "default") {
		signType  = defaultSignType;
	}

	if (!reqData) {
		reqData = {};
	}

	var data = {
		tbsData	: "",						// 서명원문
		reqCat  : "99",						// 요청구분코드
		regNo1  : regNo1,
		regNo2  : regNo2,
		custNm  : custNm,
		mpNo1   : mpNo1,
		mpNo23  : mpNo23,
		ignoreLoginCheckYn    : ignoreLoginCheckYn, 	// 본인인증시는 로그인 인증수단 체크하지 않음(변경가능 202309)
		makeNonLoginSessionYn : makeNonLoginSessionYn	// 비회원세션생성여부
		,kcbType : kcbType
		,mobileFirstOpenAuth  : mobileFirstOpenAuth
	};

	var callback = function(res) {
		if (res.sucYn == "Y") {
			var g_CI = isNull(res.ciInfoCd)?res.ciInfo:res.ciInfoCd;
			reqData.certReqType = "SA";
			reqData.certToken   = res.token;
			
			if(kcbType == "2"){
				reqData.mpNo = res.hpAuthMpNo;
				reqData.ciInfo = g_CI;
				reqData.comeanCat = res.hpAuthCp;
				reqData.resTranId = resTranId;
				doRequest("COCE0120M01S", reqData, {responseFunction : _responseKcb});

			}else{
				doRequest(resTranId, reqData, options);
			}
			
		} else {
			alertInfo("인증이 실패하였습니다.");
		}
	};
	
	/**
	 * @alias 서비스 응답처리
	 */
	
	var _responseKcb = function(tranId, res) {
		if (exceptionCheck()) {
			return;
		}
		
		if (tranId == "COCE0120M01S") {
			if(!isNull(resTranId)){
				reqData.certOpnngErnDay = res.data.resReqOpnngErnDay; 
				reqData.certComeanTyp = res.data.resReqComeanTyp; 
				doRequest(resTranId, reqData, options);
			}else{
				var retrunMbData = "";
				if(!isNull(res.data.resReqOpnngErnDay)){ 
					retrunMbData = "(" + res.data.resReqOpnngErnDay + "/" + res.data.resReqComeanTyp + ")";
				}
				alertInfo("인증이 성공하였습니다."+retrunMbData);
			}
		}
	};
	
	//로컬일때는 서명 생략
	if (false && isLocal()) {
		alertInfo("로컬 본인인증 SKIP!!", function() {
			var r = new String(new Date().getTime());
			r = r.substring(r.length - 6);

			callback({
				sucYn : "Y",
				token : r
			});
		});
	} else {
		//전자서명 팝업 호출
		openSelfAuthPopup(signType, data, callback);
	}
}


/**
 * 전자서명 후 서비스 호출
 * @alias 전자서명 후 서비스 호출
 * @param tranId doRequst tranId
 * @param reqData doRequst reqData
 * @param options doRequest options
 * @param signOptions {Object|String} 전자서명을 호출하기 위한 옵션값. String으로 지정할 경우 plainText로 취급한다.<br>
 * <ul>
 * 	<li>signType {String|Array} 전자서명수단(default: 'default')</li>
 * 	<li>addSignType {String|Array} 추가인증수단. 지정할경우 추가인증 후 전자서명 진행.<br>
 *      미리정의된 값으로 default1, default2 사용가능. 기본적으로 동일하지만 default2에는 휴대폰인증이 빠짐
 *  </li>
 * 	<li>plainText {String} 전자서명할 평문 문자열</li>
 *  <li>regNo1 {String} 사전세팅을 위한 주민번호앞자리</li>
 *  <li>regNo2 {String} 사전세팅을 위한 주민번호뒷자리</li>
 *  <li>custNm {String} 사전세팅을 위한 이름</li>
 * </ul>
 * @param reqCat {String} 요청구분코드
 */
function doSignedRequest(tranId, reqData, options, signOptions, reqCat) {

	var defaultAddSignType1 = ["pin","face","kakao","naver","authCert","finCert","mobileCert"];	// 추가인증 인증수단 요청목록1
	var defaultAddSignType2 = ["pin","face","kakao","naver","authCert","finCert"];				// 추가인증 인증수단 요청목록2
	var defaultAddSignType3 = ["pin","kakao","naver","authCert","finCert","mobileCert"];			// 추가인증 인증수단 요청목록3(계약자변경)
	var defaultSignType     = ["pin","kakao","naver","authCert","finCert"];						// 전자서명 인증수단 요청목록
	var loanSignType     	= ["kakao","authCert","finCert"];								    // 전자서명 인증수단 요청목록(대출,환급-간편인증,네이버제외)
	
	// 신규 추가인증 건
	var defaultAddSignType4 = ["pin","kakao","naver","authCert","finCert","mobileCert","kakaoBank","tossBank"];
	var newSignType     	= ["kakao","authCert","finCert","kakaoBank","tossBank"];
	
	
	var plainText       = null;
	var signType        = null;
	var addSignType     = null;
	var reqCat = null;
	var regNo1 = "", regNo2 = "", custNm = "";

	if (!signOptions) {
		alertInfo("전자서명 옵션값이 지정되지 않았습니다.");
		return;
	}
	if (typeof signOptions === "string") {
		signType    = defaultSignType;
		addSignType = null;
		plainText = signOptions;
	} else {
		signType    = signOptions.signType;
		addSignType = signOptions.addSignType;
		plainText   = signOptions.plainText;
		reqCat      = getStr(reqCat, "");
		regNo1      = getStr(signOptions.regNo1, "");
		regNo2      = getStr(signOptions.regNo2, "");
		custNm      = getStr(signOptions.custNm, "");
	}
	if (isNull(signType) || signType == "default") {
		signType    = defaultSignType;
	} else if (signType == "loanSign") {
		signType	= loanSignType;
	} else if (signType == "newSign") {
		signType	= newSignType;
	}
	
	if (addSignType == "default1") {
		addSignType = defaultAddSignType1;
	} else if (addSignType == "default2") {
		addSignType = defaultAddSignType2;
	} else if (addSignType == "default3") {
		addSignType = defaultAddSignType3;
	} else if (addSignType == "default4") {
		addSignType = defaultAddSignType4;
	}

	if (!reqData) {
		reqData = {};
	}

	
	//본인인증
	var _doSelfAuth = function() {
		var selfAuthData = {
			tbsData : "",		// 서명원문
			reqCat  : "99",		// 요청구분코드
			regNo1  : regNo1,
			regNo2  : regNo2,
			custNm  : custNm,
			useOcspYn : "Y",
			ignoreLoginCheckYn : "N", // 추가인증시는 로그인 인증수단 체크하여 제외처리
		};

		//본인인증 callback
		var selfAuthCallback = function(certRes) {

			var selfAuthReqData = {};
			if (certRes.sucYn == "Y") {
				//중복팝업 오류때문에 기존 인증 팝업이 닫힐때까지 대기
				var doSignCaller = function() {
					var view = getCurViewNm();
					view = view.substring(view.lastIndexOf("/") + 1);
					var signPopupId = view + "_Popup_openSignPopup_";
					
					if ($("#" + signPopupId).length > 0) {
						setTimeout(doSignCaller, 100);
					} else {
						setTimeout(function() {
							_doSign(certRes.certType, certRes.token);
						}, 100);
					}
				}
					//doSignCaller();
				
				alertInfo("고객 본인확인을 위한<br><strong style='color: #ea7404; font-weight: 700;'>추가인증</strong>이 정상 처리되었습니다." 
						+ "<br>마지막으로 <strong style='color: #ea7404; font-weight: 700;'>전자서명</strong>을 진행하시면<br>업무처리가 완료됩니다."
						+ "<br><br>전자금융거래 시 보안을 강화하고<br>보이스피싱, 해킹 등 금융사기로부터<br>고객님의 자산을 안전하게 보호하기 위해<br>꼭 필요한 절차입니다."
						, function() {
					doSignCaller();
				});
				
			} else {
				alertInfo("인증이 실패하였습니다.");
			}
		};

		//로컬일때는 서명 생략
		if (false && isLocal()) {

			alertInfo("로컬 추가인증 SKIP!!", function() {
				var r = new String(new Date().getTime());
				r = r.substring(r.length - 6);

				selfAuthCallback({
					sucYn : "Y",
					token : r
				});
			});
		} else {
			//본인인증 팝업 호출
			openSelfAuthPopup(addSignType, selfAuthData, selfAuthCallback);
		}
	}

	//전자서명
	var _doSign = function(addSignCertType, token) {
		var data = {
			tbsData : plainText,			// 서명원문
			reqCat  : getStr(reqCat, "99"),	// 요청구분코드
			regNo1  : regNo1,
			regNo2  : regNo2,
			custNm  : custNm,
		};
		
		console.log("addSignCertType : " + addSignCertType);
		
		//추가인증이 있을 경우 추가인증에서 사용한 인증수단은 전자서명에서 제거
		//2022.04.14 김도헌수석 요청으로 추가인증수단으로 사용한 인증수단 전자서명제거로직 주석처리 
		/*
		if (!isNull(addSignType) && !isNull(addSignCertType)) {
			if (signType.indexOf(addSignCertType) >= 0) {
				signType.splice(signType.indexOf(addSignCertType), 1);
			}
		}
		*/

		token = getStr(token, "");	//추가인증 토큰값

		//전자서명 callback
		var digitalSignCallback = function(certRes) {
			if (certRes.sucYn == "Y") {
				reqData.certReqType   = "DS";
				reqData.certSeqno     = certRes.seqno;
				reqData.certToken     = token;
				reqData.certAddSignYn = (addSignType != null) ? "Y" : "N";	//추가인증사용여부
				reqData.beforeDtm	  = certRes.beforeDtm;
				doRequest(tranId, reqData, options);
			} else {
				alertInfo("인증이 실패하였습니다.");
			}
		};

		//로컬일때는 서명 생략
		if (false && isLocal()) {

			alertInfo("로컬 전자서명 SKIP!!", function() {
				var r = new String(new Date().getTime());
				r = r.substring(r.length - 6);

				digitalSignCallback({
					sucYn : "Y",
					seqno : r
				});
			});
		} else {
			//전자서명 팝업 호출
			openDigitalSignPopup(signType, data, digitalSignCallback);
		}
	}

	if (addSignType != null) {
		_doSelfAuth();
	} else {
		_doSign();
	}
}

/**
 * @alias 은행선택 팝업 호출
 * @param callback {Function} 은행정보를 파라메터로 받는 콜백 함수. 파라메터는 bankNm, bankCd 필드를 가지는 Object
 * @param btn ?{String|Object} 버튼지정. 지정할 경우 버튼명을 선택된 은행명으로 자동변경처리.
 * @param option ?{Object|String} 은행선택 팝업 호출시 지정할 옵션값. String으로 지정할 경우 bankArr에 선언된 은행타입을 기준으로 세팅.
 *         - option.listType : 은행목록 유형
 */
function openBankSelectPopup(callback, btn, option) {

	if (btn) {
		if (typeof btn === "string") {
			btn = $("#" + btn);
		} else {
			btn = $(btn);
		}
		//초기화시의 기본값 저장
		if (!btn.is("[data-default]")) {
			if (btn.is("button")) {
				if (btn.find("span").length > 0) {
					btn.attr("data-default", btn.find("span").html());
				} else {
					btn.attr("data-default", btn.html());
				}
			} else {
				btn.attr("data-default", btn.val());
			}
		}
	}

	var listType = "";
	if (typeof option === "string") {
		listType = option;
	} else if (typeof option === "object") {
		listType = getStr(option.listType, "");
	}

	openLayerPopup("/bin/CM/00/HHCM00050P", "bankSelectPopup",  {
		isCurtainYn : true,
		callback : callback,
		data : {
			listType : listType
		}
	}).then(function(data) {

		if (data && data.bankNm && btn) {
			if (btn.find("span").length > 0) {
				btn.find("span").html(data.bankNm);
			} else {
				btn.val(data.bankNm);
				btn.text(data.bankNm);
			}
			var clazz = nvl(btn.attr("class"));
			clazz = clazz.replace(/bank\d{3}|stock\d{3}/g, "").replace(/ +/g, " ");
			clazz += " " + data.bankClass;
			btn.attr("class", clazz);
		}
	});
}

/**
 * @alias 대출상환 은행선택 팝업 호출
 * @param callback {Function} 은행정보를 파라메터로 받는 콜백 함수. 파라메터는 bankNm, bankCd 필드를 가지는 Object
 * @param btn ?{String|Object} 버튼지정. 지정할 경우 버튼명을 선택된 은행명으로 자동변경처리.
 *
 * TODO 아래 구분 사용해야 하는지 확인
 * @param gubun "01" 보험계약대출상환가능은행 HHLF01007P
 * "03" 일반대출 상환가능은행 		HHLF03009P
 * "06" 큰글씨 보험계약대출 상환가능은행 		HHLF06004P
 * "BR" 법인고객인터넷창구 보험계약대출 상환가능은행 		HHBR02042P
 *
 * @param type : select | view  view 전달 시 은행 선택 체크 및 문구 없이 조회만 가능
 */
//대출	보험계약대출	보험계약대출상환가능은행 HHLF01007P
//대출	일반대출	일반대출 상환가능은행 		HHLF03009P
//대출	큰글씨	(큰글씨) 보험계약대출 상환가능은행 		HHLF06004P
//법인고객인터넷창구	보험계약대출	공통 (팝업)보험계약대출 상환가능은행 		HHBR02042P

function openLoanBankSelectPopup(gubun, callback, btn, type) {

	if(isNull(gubun)) gubun = "01";

	popUrl = "/bin/LF/01/HHLF01007P";

	if(gubun == "01" || gubun == "BR"){
		// popUrl = "/bin/LF/01/HHLF01007P";
	}else if(gubun == "03"){
		popUrl = "/bin/LF/03/HHLF03009P";
	}else if(gubun == "06"){
		popUrl = "/bin/LF/06/HHLF06004P";
	}

	if (btn) {
		if (typeof btn === "string") {
			btn = $("#" + btn);
		} else {
			btn = $(btn);
		}
		//초기화시의 기본값 저장
		if (!btn.is("[data-default]")) {
			if (btn.is("button")) {
				if (btn.find("span").length > 0) {
					btn.attr("data-default", btn.find("span").html());
				} else {
					btn.attr("data-default", btn.html());
				}
			} else {
				btn.attr("data-default", btn.val());
			}
		}
	}

	openLayerPopup(popUrl, "bankSelectPopup",  {
		callback : callback
	  , isCurtainYn : true
	  , data : { type : type }
	}).then(function(data) {

		if (data && data.bankNm && btn) {
			if (btn.find("span").length > 0) {
				btn.find("span").html(data.bankNm);
			} else {
				btn.val(data.bankNm);
				btn.text(data.bankNm);
			}
			var clazz = btn.attr("class");
			clazz = clazz.replace(/bank\d{3}|stock\d{3}/g, "").replace(/ +/g, " ");
			clazz += " " + data.bankClass;
			btn.attr("class", clazz);
		}
	});
}

/**
 * 예금주체크(보안키패드 미적용)
 * @alias 예금주체크(보안키패드 미적용)
 * @param bankCd 은행코드
 * @param actNo 계좌번호
 * @param callback bankCd, actNo, dptrNm 을 값으로 가지는 Object를 파라메터로 받는 콜백함수.
 */
function checkDptrNm(bankCd, actNo, callback) {

	if (isNull(bankCd)) {
		alertInfo("은행을 선택해주세요.");
		return;
	}
	if (isNull(actNo)) {
		alertInfo("계좌번호를 입력해주세요.");
		return;
	}
	if (!/^\d+$/.test(actNo)) {
		alertInfo("계좌번호는 숫자로만 입력해주세요.");
		return;
	}

	var checkDptrNmResponse = function(tran, res) {
		if (res.data.rsltCat == "00") {
			$("#ipt_dptrNm").val(res.data.dptrNm);

			var resultData = {
				bankCd : bankCd,
				actNo  : actNo,
				dptrNm : res.data.dptrNm
			}
			executeFunction(callback, [resultData])
		} else if (res.data.rsltCat == "99") {
			alertInfo("입력하신 계좌의 예금주명이 로그인사용자와 일치하지 않습니다.");
		} else {
			alertInfo("예금주 조회가 실패하였습니다.");
		}
	};

	doRequest("HHZZ0030M01S", {
		curMenuId : getBizMenuId(),
		bankCd    : bankCd,
		actNo     : actNo
	}, {
		responseFunction : checkDptrNmResponse
	});
}

/**
 * 예금주체크(보안키패드적용)
 * @alias 예금주체크(보안키패드적용)
 * @param formId 보안키패드 form ID
 * @param bankCd 은행코드
 * @param actNo 계좌번호(가상화된값 그대로 넘김. 입력여부체크용)
 * @param callback resultCd, resultCat, bankCd, actNo, dptrNm 을 값(마스킹적용)으로 가지는 Object를 파라메터로 받는 콜백함수.
 *        - resultCat : 00(성공), 99(예금주불일치), XX(예금주체크시 오류발생)
 */
function checkDptrNmSecure(formId, bankCd, actNo, callback) {

	if (isNull(formId)) {
		alertInfo("보안입력필드 form id값이 없습니다.");
		return;
	}
	if (isNull(bankCd)) {
		alertInfo("은행을 선택해주세요.");
		return;
	}
	if (isNull(actNo)) {
		alertInfo("계좌번호를 입력해주세요.");
		return;
	}

	var clsKey = $("#" + formId).find("[name='clsKey']").val();

	var checkDptrNmResponse = function(tran, res) {
		if (res.data.rsltCat == "00") {
			$("#ipt_dptrNm").val(res.data.dptrNm);

			var resultData = {
				resultCd  : "S",
				resultCat : res.data.rsltCat,
				bankCd    : bankCd,
				actNo     : res.data.actNo,
				dptrNm    : res.data.dptrNm,
			}
			executeFunction(callback, [resultData])
		} else if (res.data.rsltCat == "99") {
			alertInfo("입력하신 계좌의 예금주명이 로그인사용자와 일치하지 않습니다.", function() {
				var resultData = {
					resultCd  : "E",
					resultCat : res.data.rsltCat,
				}
				executeFunction(callback, [resultData])
			});
		} else {
			alertInfo("예금주 조회가 실패하였습니다.", function() {
				var resultData = {
					resultCd : "E",
				}
				executeFunction(callback, [resultData])
			});
		}
	};

	writeSecureStepData(formId).then(function() {
		doRequest("HHZZ0030M02S", {
			curMenuId : getBizMenuId(),
			clsKey    : clsKey
		}, {
			responseFunction : checkDptrNmResponse
		});
	});
}


/**
 * 예금주체크(보안키패드제거) - 2025.04.08 (보안키패드 사용했던 페이지에서 보안키패드 제거 처리)
 * @alias 예금주체크(보안키패드제거)
 * @param formId 
 * @param bankCd 은행코드
 * @param actNo 계좌번호(가상화된값 그대로 넘김. 입력여부체크용)
 * @param callback resultCd, resultCat, bankCd, actNo, dptrNm 을 값(마스킹적용)으로 가지는 Object를 파라메터로 받는 콜백함수.
 *        - resultCat : 00(성공), 99(예금주불일치), XX(예금주체크시 오류발생)
 */
function checkDptrNmNonSecure(formId, bankCd, actNo, callback) {

	if (isNull(bankCd)) {
		alertInfo("은행을 선택해주세요.");
		return;
	}
	if (isNull(actNo)) {
		alertInfo("계좌번호를 입력해주세요.");
		return;
	}
	if (!/^\d+$/.test(actNo)) {
		alertInfo("계좌번호는 숫자로만 입력해주세요.");
		return;
	}

	var checkDptrNmResponse = function(tran, res) {

		if (res.data.rsltCat == "00") {
			$("#ipt_dptrNm").val(res.data.dptrNm);

			var resultData = {
				resultCd  : "S",
				resultCat : res.data.rsltCat,
				bankCd    : bankCd,
				actNo  : actNo,
				dptrNm : res.data.dptrNm
			}
			console.log(JSON.stringify(res.data));
			executeFunction(callback, [resultData])
		} else if (res.data.rsltCat == "99") {
			alertInfo("입력하신 계좌의 예금주명이 로그인사용자와 일치하지 않습니다.", function() {
				var resultData = {
					resultCd  : "E",
					resultCat : res.data.rsltCat,
				}
				executeFunction(callback, [resultData])
			});
		} else {
			alertInfo("예금주 조회가 실패하였습니다.", function() {
				var resultData = {
					resultCd : "E",
				}
				executeFunction(callback, [resultData])
			});
		}
	};

	writeSecureStepData(formId).then(function() {
		doRequest("HHZZ0030M03S", {
			curMenuId : getBizMenuId(),
			bankCd    : bankCd,
			actNo     : actNo
		}, {
			responseFunction : checkDptrNmResponse
		});
	});
}


/**
 * 계좌직접입력 초기화
 * @alias 계좌직접입력 초기화
 * @param directInputSelector {String} 계좌직접입력 필드 지정을 위한 id, 혹은 '.'으로시작하는 클래스명. 은행코드, 계좌번호, 예금주명 필드를 모두 포함하는 영역으로 지정.
 * @param formId {String} 계좌직접입력 보안입력 form id
 * @param dptrNmCheckCallback {Function|String} 예금주 체크 후 실행될 콜백(resultCd, resultCat, bankCd, actNo, dptrNm (마스킹적용)을 포함하는 JSON를 파라메터로 넘김)
 *        - resultCd  : S(성공) , E(실패)
 * 		  - resultCat : resultCd = 'S'일경우 00(성공), resultCd = 'E' 일경우 99(예금주불일치), XX(예금주체크시 오류발생)
 */
function initActDirectInput(directInputSelector, formId, dptrNmCheckCallback) {

	if (isNull(directInputSelector)) {
		return;
	}

	var direct;
	if (/^#/.test(directInputSelector) || /^\./.test(directInputSelector)) {
		direct = $(directInputSelector);
	} else {
		directInputSelector = "#" + directInputSelector;
		direct = $(directInputSelector);
	}

	var clsKey       = direct.find("[name='clsKey']").val() || direct.find("[name='clsKey']").attr("data-default");
	var bankCdInp    = $(direct.find("[name='bankCd'],[name='bankCd_" + clsKey + "']")[0]);
	var bankNmInp    = $(direct.find("[name='bankNm'],[name='bankNm_" + clsKey + "']")[0]);
	var dptrNmInp    = $(direct.find("[name='dptrNm'],[name='dptrNm_" + clsKey + "']")[0]);
	var actNoInp     = $(direct.find("[name='actNo'],[name='actNo_" + clsKey + "']")[0]);
	var maskActNoInp = direct.find("[name='maskActNo']");

	var bankSelectBtn   = direct.find(".bankSelect");
	var checkDptrNmBtn  = direct.find(".checkDptrNm:not(.customCheckDptrNm)");

	//은행선택 버튼 이벤트 지정
	bankSelectBtn.on("click", function() {
		// 대출관련 은행목록
		var loanBankTyp = (/loanBank(00|01|02|03|06|BR)/.exec($(this).attr("class")) || [])[1];
		
		// 기존 bankArr 사용하여 은행목록 호출  class="bankSelectBtn selBank(배열코드)"
		var selBankTyp = (/selBank(A|B|C|D|E|F|G|H)/.exec($(this).attr("class")) || [])[1];

		var bankSelectCallback = function(data) {
			if (data) {
	            if (bankCdInp.val() != data.bankCd) {
	            	checkDptrNmBtn.removeClass("active");
	            	dptrNmInp.val("");
	            }
	            bankCdInp.val(data.bankCd);
	            bankNmInp.val(data.bankNm);
	        }
		};

		if (!isNull(loanBankTyp)) {
			if (loanBankTyp == "00") {
				openBankSelectPopup(bankSelectCallback, bankSelectBtn, "E");
			} else {
				openLoanBankSelectPopup(loanBankTyp, bankSelectCallback, bankSelectBtn);
			}
		} else {
			if (!isNull(selBankTyp)) {
				openBankSelectPopup(bankSelectCallback, bankSelectBtn, selBankTyp);
			} else {
				openBankSelectPopup(bankSelectCallback, bankSelectBtn);
			}
		}
	});

	//예금주체크 버튼 이벤트 지정
	checkDptrNmBtn.on("click", function() {
		var __checkDptrNmCallback = function(result) {
    		if (result.resultCd == "S") {
    			checkDptrNmBtn.addClass("active");
    			bankCdInp.val(result.bankCd);
	            bankNmInp.val(result.bankNm);
	            bankSelectBtn.text(result.bankNm);
	    		dptrNmInp.val(result.dptrNm);
	    		maskActNoInp.val(result.actNo);
    		} else {
    			checkDptrNmBtn.removeClass("active");
	    		dptrNmInp.val("");
	    		maskActNoInp.val("");
    		}
    		
    		executeFunction(dptrNmCheckCallback, [result]);
    	};

    	checkDptrNmSecure(formId, bankCdInp.val(), actNoInp.val(), __checkDptrNmCallback);
	});

    //보안키패드 적용으로 인해 focus 시 입력값이 초기화 되므로 focus시 계좌확인결과 초기화.
    $(document).on("focus", directInputSelector + " " + "[name='actNo'],[name='actNo_" + clsKey + "']", function() {
    	checkDptrNmBtn.removeClass("active");
    	dptrNmInp.val("");
    });
    
    //계좌번호 보안키패드 입력시 입력완료하지 않고 예금주 확인이나 다음진행 버튼 클릭을 방지하기 위해 방어로직 설정
    //보안키패드가 열릴때 버튼 비활성화, 닫힐때 원래상태 복귀
    $(document).on("nppfs-npv-after-show", "[name^='actNo'][npkencrypt='on']", function(e) {
    	//예금주확인, 다음 버튼 비활성화
    	$("button.checkDptrNm,.fixed_btm_btns button.btn.primary").each(function(k, v) {
    		var btn = $(v);
    		//기존에 원래 disabled 상태일경우 처리하지 않음
    		if (btn.is(":disabled")) {
    			btn.attr("data-state-disabled", "true");
    		} else {
    			btn.prop("disabled", true);
    		}
    	});
	});
	$(document).on("nppfs-npv-after-hide", "[name^='actNo'][npkencrypt='on']", function(e) {
		if ($(".nppfs-keypad-div .nppfs-keypad:visible").length == 0) {
			$("button.checkDptrNm,.fixed_btm_btns button.btn.primary").each(function(k, v) {
				var btn = $(v);
				//기존에 원래 disabled 상태일경우 처리하지 않음
				if (btn.is("[data-state-disabled='true']")) {
					btn.removeAttr("data-state-disabled");
				} else {
					btn.prop("disabled", false);
				}
			});
		}
	});
}


/**
 * 계좌직접입력 초기화(보안키패드제거)
 * @alias 계좌직접입력 초기화
 * @param directInputSelector {String} 계좌직접입력 필드 지정을 위한 id, 혹은 '.'으로시작하는 클래스명. 은행코드, 계좌번호, 예금주명 필드를 모두 포함하는 영역으로 지정.
 * @param formId {String} 계좌직접입력 보안입력 form id
 * @param dptrNmCheckCallback {Function|String} 예금주 체크 후 실행될 콜백(resultCd, resultCat, bankCd, actNo, dptrNm (마스킹적용)을 포함하는 JSON를 파라메터로 넘김)
 *        - resultCd  : S(성공) , E(실패)
 * 		  - resultCat : resultCd = 'S'일경우 00(성공), resultCd = 'E' 일경우 99(예금주불일치), XX(예금주체크시 오류발생)
 */
function initActDirectInputNonNOS(directInputSelector, formId, dptrNmCheckCallback) {

	if (isNull(directInputSelector)) {
		return;
	}

	var direct;
	if (/^#/.test(directInputSelector) || /^\./.test(directInputSelector)) {
		direct = $(directInputSelector);
	} else {
		directInputSelector = "#" + directInputSelector;
		direct = $(directInputSelector);
	}

	var clsKey       = direct.find("[name='clsKey']").val() || direct.find("[name='clsKey']").attr("data-default");
	var bankCdInp    = $(direct.find("[name='bankCd'],[name='bankCd_" + clsKey + "']")[0]);
	var bankNmInp    = $(direct.find("[name='bankNm'],[name='bankNm_" + clsKey + "']")[0]);
	var dptrNmInp    = $(direct.find("[name='dptrNm'],[name='dptrNm_" + clsKey + "']")[0]);
	var actNoInp     = $(direct.find("[name='actNo'],[name='actNo_" + clsKey + "']")[0]);
	var maskActNoInp = direct.find("[name='maskActNo']");

	var bankSelectBtn   = direct.find(".bankSelect");
	var checkDptrNmBtn  = direct.find(".checkDptrNm:not(.customCheckDptrNm)");

	//은행선택 버튼 이벤트 지정
	bankSelectBtn.on("click", function() {
		// 대출관련 은행목록
		var loanBankTyp = (/loanBank(00|01|02|03|06|BR)/.exec($(this).attr("class")) || [])[1];
		
		// 기존 bankArr 사용하여 은행목록 호출  class="bankSelectBtn selBank(배열코드)"
		var selBankTyp = (/selBank(A|B|C|D|E|F|G|H)/.exec($(this).attr("class")) || [])[1];

		var bankSelectCallback = function(data) {
			if (data) {
	            if (bankCdInp.val() != data.bankCd) {
	            	checkDptrNmBtn.removeClass("active");
	            	dptrNmInp.val("");
	            }
	            bankCdInp.val(data.bankCd);
	            bankNmInp.val(data.bankNm);
	        }
		};

		if (!isNull(loanBankTyp)) {
			if (loanBankTyp == "00") {
				openBankSelectPopup(bankSelectCallback, bankSelectBtn, "E");
			} else {
				openLoanBankSelectPopup(loanBankTyp, bankSelectCallback, bankSelectBtn);
			}
		} else {
			if (!isNull(selBankTyp)) {
				openBankSelectPopup(bankSelectCallback, bankSelectBtn, selBankTyp);
			} else {
				openBankSelectPopup(bankSelectCallback, bankSelectBtn);
			}
		}
	});

	//예금주체크 버튼 이벤트 지정
	checkDptrNmBtn.on("click", function() {
		var __checkDptrNmCallback = function(result) {
    		if (result.resultCd == "S") {
    			checkDptrNmBtn.addClass("active");
    			bankCdInp.val(result.bankCd);
	            bankNmInp.val(result.bankNm);
	            bankSelectBtn.text(result.bankNm);
	    		dptrNmInp.val(result.dptrNm);
	    		maskActNoInp.val(result.actNo);
    		} else {
    			checkDptrNmBtn.removeClass("active");
	    		dptrNmInp.val("");
	    		maskActNoInp.val("");
    		}
    		
    		executeFunction(dptrNmCheckCallback, [result]);
    	};

    	checkDptrNmNonSecure(formId, bankCdInp.val(), actNoInp.val(), __checkDptrNmCallback);
	});

    //보안키패드 적용으로 인해 focus 시 입력값이 초기화 되므로 focus시 계좌확인결과 초기화.
    $(document).on("focus", directInputSelector + " " + "[name='actNo'],[name='actNo_" + clsKey + "']", function() {
    	checkDptrNmBtn.removeClass("active");
    	dptrNmInp.val("");
    });
    
    //계좌번호 보안키패드 입력시 입력완료하지 않고 예금주 확인이나 다음진행 버튼 클릭을 방지하기 위해 방어로직 설정
    //보안키패드가 열릴때 버튼 비활성화, 닫힐때 원래상태 복귀
    $(document).on("nppfs-npv-after-show", "[name^='actNo'][npkencrypt='on']", function(e) {
    	//예금주확인, 다음 버튼 비활성화
    	$("button.checkDptrNm,.fixed_btm_btns button.btn.primary").each(function(k, v) {
    		var btn = $(v);
    		//기존에 원래 disabled 상태일경우 처리하지 않음
    		if (btn.is(":disabled")) {
    			btn.attr("data-state-disabled", "true");
    		} else {
    			btn.prop("disabled", true);
    		}
    	});
	});
	$(document).on("nppfs-npv-after-hide", "[name^='actNo'][npkencrypt='on']", function(e) {
		if ($(".nppfs-keypad-div .nppfs-keypad:visible").length == 0) {
			$("button.checkDptrNm,.fixed_btm_btns button.btn.primary").each(function(k, v) {
				var btn = $(v);
				//기존에 원래 disabled 상태일경우 처리하지 않음
				if (btn.is("[data-state-disabled='true']")) {
					btn.removeAttr("data-state-disabled");
				} else {
					btn.prop("disabled", false);
				}
			});
		}
	});
}

/**
 * @alias 이미지 뷰어 오픈
 * @param imageList {Array} 이미지 목록<br>
 *        배열에는 {path, title} 정보세팅
 * @param selIndex {Number} 목록이 여러건일 경우 최초 보여줄 이미지 인덱스 지정
 */
function openImageViewer(imageList, selIndex, useBase64) {

	if (!imageList || imageList.length == 0) {
		alertInfo("이미지가 존재하지 않습니다.");
		return;
	}

	if (!/^\d+$/.test(selIndex)) {
		selIndex = 0;
	}

	openLayerPopup("/bin/CM/00/HHCM00009P", "imageViewerPop", {
		data : {
			imageList : imageList,
			selIndex  : selIndex,
			useBase64 : useBase64,
		}
	});
}


/**
 * @alias 상품안내 페이지 이동 공통함수
 * goProdView('2186');
 */
function goProdPage(prodCd) {
	alertInfo(prodCd +"<br/> 상품안내로 이동");
};

/**
 * 화면 최상단 이동. 모바일/PC 화면의 메인/팝업 화면 스크롤 방식이 상이하여 공통 처리용으로 사용.
 * @alias 화면 최상단 이동.
 * @param ?{String} 팝업 id. 지정하지 않을 경우 메인화면으로 기본값 처리. 숫자값으로 지정할 경우 target은 메인화면으로 받은 숫자파라메터는 delay로 취급한다.
 * @param ?{Number} 스크롤 딜레이(default:100)
 */
function setScrollTop(target, delay) {
	if (isNull(target)) {
		target = "html";
	} else if (typeof target === "number") {
		delay = target;
		target = "html";
	} else if (/^[^.#]/.test(target)) {
		target = "#" + target;
	}

	//팝업이 아닐때는 항상 전체화면 기준
	if ($(target).parents(".dialog").length == 0) {
		target = "html";
	}

	if (isNaN(Number(delay))) {
		delay = 100;
	}

	var container = $(target);
	var subContainer;

	//mCustomScrollbar 사용인 경우
	if (container.find(".scrollbar.mCustomScrollbar").length > 0) {
		container = container.find(".scrollbar.mCustomScrollbar");
		container.mCustomScrollbar("scrollTo", 0, {scrollInertia : delay});
	}
	//팝업인 경우
	else if (container.find(".dialog_content").length > 0) {
		container.find(".dialog_content").animate({scrollTop : 0}, delay);
	}
	//그외
	else {
		container.animate({scrollTop : 0}, delay);
	}
}

/**
 * 화면 컴포넌트 포커스 처리. 모바일/PC 화면의 메인/팝업 화면 스크롤 방식이 상이하여 공통 처리용으로 사용.
 * @alias 화면 컴포넌트 포커스 처리.
 * @param {String|Object} <b>jquery selector</b> 혹은 jquery객체
 * @param ?{Number} 스크롤 딜레이(default:100)
 * @param ?{String|Boolean} 지정한 selector를 최상단으로 위치하도록 스크롤 처리 할지 여부. 지정하지 않거나 false|N일 경우 화면 표시영역 중간에 위치시킨다.
 */
function setFocus(selector, delay, topYn) {

	if (delay === null || delay === undefined || isNaN(Number(delay))) {
		delay = 100;
	}

	topYn = getBoolean(topYn, false);
	var container;
	var subContainer;
	var scrollPos;

	var _innerSetFocus = function() {
		//mCustomScrollbar 사용인 경우
		if ($(selector).parents(".scrollbar.mCustomScrollbar").length > 0) {
			container    = $(selector).parents(".scrollbar.mCustomScrollbar");
			subContainer = container.find(".mCSB_container");
			scrollPos    = $(selector).offset().top - subContainer.offset().top;
			
			if (!topYn) {
				scrollPos = scrollPos - (container.height() / 2) + ($(selector).height() / 2) + 40;
			}
			
			if (scrollPos > ($(selector).offset().top - subContainer.offset().top)) {
				scrollPos = $(selector).offset().top - subContainer.offset().top;
			}

			if (scrollPos < 0) {
				scrollPos = 0;
			}

			container.mCustomScrollbar("scrollTo", scrollPos, {scrollInertia : delay});
			//mCustomScrollbar는 최초 선언시 콜백을 미리 선언해야하고 option으로 선언뒤 변경이 불가능하여 setTimeout으로 focus 처리
			if (delay > 0) {
				setTimeout(function() {
					$(selector).focus();
				}, (delay + 50));
			} else {
				$(selector).focus();
			}
		} else {
			//팝업인경우
			if ($(selector).parents(".dialog").length > 0) {
				container    = $(selector).parents(".dialog_content");
				subContainer = container.find(".scrollbar");
				var subContainerTop = 0;
				if (subContainer.length > 0) {
					subContainerTop = subContainer.offset().top;
				}
				scrollPos    = $(selector).offset().top - subContainerTop;
				if (!topYn) {
					scrollPos = scrollPos - (container.height() / 2) + ($(selector).height() / 2) + 40;
				}

				header = container.prevUntil().filter(".dialog_header");

				if (scrollPos > ($(selector).offset().top - subContainerTop + header.height())) {
					scrollPos = $(selector).offset().top - subContainerTop + header.height();
				}
			}
			//메인페이지인 경우
			else {
				container = $("html");
				scrollPos = $(selector).offset().top;
				if (!topYn) {
					scrollPos = scrollPos - (container.height() / 2) + ($(selector).height() / 2) + 40;
				}

				if (!isMobile) {
					if ($('html.lock').length == 0) {
						//현재 고정상단영역이 없고 스크롤할 위치가 헤더크기보다 큰 경우(스크롤 후 고정상단영역 생김)
						if ($("#wrap").is(":not(.fixed)") && $("#header").height() < scrollPos) {
							scrollPos = scrollPos - ($(".breadcrumbs_cont").height() + 5);	//기존 메뉴경로 표시영역이 fix ed로 바뀌여 해당 높이가 계산에서 제외 되므로 포지션 조정
							//상단고정영역이 스크롤한 위치를 가릴 경우 스크롤 위치 조정
							var afterSelectorOffsetTop = $(selector).offset().top - $(".breadcrumbs_cont").height();
							if (scrollPos + ($(".breadcrumbs_cont").height() + 5) > afterSelectorOffsetTop) {
								scrollPos = afterSelectorOffsetTop - ($(".breadcrumbs_cont").height() + 5);
							}
						}
						//현재 고정상단영역이 있고 스크롤할 위치가 헤더크기보다 작은 경우(스크롤 후 고정상단영역 사라짐)
						else if ($("#wrap").is(".fixed") && $("#header").height() >= scrollPos) {
							scrollPos = scrollPos + ($(".breadcrumbs_cont").height() + 5);
						}
						//현재 고정상단영역이 있을 경우
						else if ($("#wrap").is(".fixed")) {
							//상단고정영역이 스크롤한 위치를 가릴 경우 스크롤 위치 조정
							if (scrollPos + ($(".breadcrumbs_cont").height() + 5) > $(selector).offset().top) {
								scrollPos = $(selector).offset().top - ($(".breadcrumbs_cont").height() + 5);
							}
						}
					}
				}
			}

			if (scrollPos < 0) {
				scrollPos = 0;
			}

			container.animate({scrollTop : scrollPos}, delay, "", function() {
				$(selector).focus();
			});
		}
	}

	//팝업 callback에서 호출할때 화면 lock 걸린 상태이면 높이 계산을 정상적으로 못하므로 lock 풀릴때까지 기다린다.
	//공통기능에서 lock 대기시간이 100ms 이므로 그보다 딜레이를 크게 지정
	if ($("html").is(".lock")) {
		setTimeout(_innerSetFocus, 120);
	} else {
		_innerSetFocus();
	}
}

/**
 * 지점찾기 페이지 이동
 * @alias 지점찾기 페이지 이동
 * @param bzCat ?{String} 업무구분. 지정하지 않을 경우 전체
 */
function openBranchList(bzCat) {
	if( ENV_INFO.isMobile && ENV_INFO.isApp ){
		goView("/bin/CM/00/HHCM00020M", {bzCat : nvl(bzCat, "")	}, {});
	}else{
		goView("/bin/CM/00/HHCM00020M", {bzCat : nvl(bzCat, "")	}, {targetId : "_blank"	});
	}
}

/**
 * 지점찾기 상세페이지 이동
 * @alias 지점찾기 상세페이지 이동
 * @param brCd {String} 지점코드
 */
function openBranchDetail(brCd) {

	if (isNull(brCd)) {
		alertInfo("지점코드가 없습니다.");
	}

	goView("/bin/CM/00/HHCM00021M", {
		brCd : brCd
	});
}

/**
 * @alias 대출상담신청
 * @param type {String} 대출종목코드
 */
function applLoanCnsl(loanCd){

	openLayerPopup("/bin/LF/03/HHLF03101P", "hhlf03101PopupLayer",{
		data : {
			loanValue : loanCd
		}
	});

}

/**
 * @alias ui_common 함수 적용
 * @param type {String} 적용할 ui_common 기능<br>
 *        [적용가능목록]
 *          <ul>
 *          	<li>tab</li>
 *          	<li>tabSelect</li>
 *          	<li>accordion</li>
 *          	<li>toggle</li>
 *          	<li>scrollbar</li>
 *          </ul>
 * @param target {String} 적용할 영역. 지정하지 않을 경우 전체화면 대상으로 처리.
 * @param forced {Boolean} 강제적용여부. 컨텐츠 변경 후 기능 재적용이 필요할경우 true로 지정(default : false). 지정하지 않을 경우 기존에 적용된 항목은 skip한다.
 */
function applyUiCommon(type, target, forced) {

	var UI_COMMON_MAP = {
		"tab"       : {
			className : ".tab_section",
			callFunc  : $.fn.tab,
			applyType : "A",		//A:전체, P:PC, M:모바일
		},
		"tabSelect" : {
			className : ".tab_select",
			callFunc  : $.fn.tabSelect,
			applyType : "M",		//A:전체, P:PC, M:모바일
		},
		"accordion" : {
			className : ".accordion",
			callFunc  : $.fn.accordion,
			applyType : "A",		//A:전체, P:PC, M:모바일
		},
		"toggle"    : {
			className : ".m_toggle_btn,.m_toggle_cont",
			callFunc  : $.fn.toggle,
			applyType : "A",		//A:전체, P:PC, M:모바일
		},
		"scrollbar" : {
			className : ".scrollbar,.horizon_scrollbar",
			callFunc  : $.fn.scrollbar,
			applyType : "A",		//A:전체, P:PC, M:모바일	//scroll자체는 PC에서만 동작하지만 가로스크롤 안내 영역표시는 공통적용이라 A로 설정
		},
	};

	if (!type || !UI_COMMON_MAP[type]) {
		return;
	}

	forced = getBoolean(forced, false);

	var className = UI_COMMON_MAP[type].className;
	var callFunc  = UI_COMMON_MAP[type].callFunc;
	var applyType = UI_COMMON_MAP[type].applyType;

	//모바일인데 적용타입이 전체나 모바일이 아니면 실행안함
	if (isMobile && !equalsOr(applyType, "A|M")) {
		return;
	}

	//PC인데 적용타입이 전체나 PC가 아니면 실행안함
	if (!isMobile && !equalsOr(applyType, "A|P")) {
		return;
	}

	var comp;

	//영역이 지정되었을 경우에는 해당영역에서 찾음
	if (isNull(target)) {
		comp = __s(className);
	} else {
		comp = __s(target, className);
	}

	if (forced) {
		comp.removeClass("ui_common_ready");

		if (type == "scrollbar") {
			comp.filter(".mCustomScrollbar").mCustomScrollbar("destroy");
		}

		callFunc(comp.closest(".dialog_content,#container"));
	} else if (comp.filter(":not(.ui_common_ready)").length > 0) {
		if (type == "scrollbar") {
			//document ready시 최초 적용된 mCustomScrollbar는 ui_common_ready 클래스가 적용되지 않으므로 기적용된건은 클래스 추가.
			comp.filter(".mCustomScrollbar").addClass("ui_common_ready");
		}
		callFunc(comp.closest(".dialog_content,#container"));
	}
}

/**
 * @alias 전자금융거래회원 탈퇴페이지 이동
 */
function withdrawalElecFinaDlMbr() {
	goView("/bin/MY/02/HHMY02110M");
}

/**
 * 파일업로드 컴포넌트 생성이후 호출되는 콜백
 * @alias 파일업로드 컴포넌트 생성이후 호출되는 콜백
 * @param uploadId
 */
function DEXT5UPLOAD_OnCreationComplete_Biz(uploadID) {
	if (isHH() || isGE() || isCH()) {
		//기본 업로드 컴포넌트 스타일 변경을 위한 css inject
		var iframeId = "dext5uploader_frame_" + uploadID;
		if ($("#" + iframeId).length > 0) {
			$($("#" + iframeId)[0].contentDocument).find("head").append('<link type="text/css" rel="stylesheet" href="' + getWebPath() + '/assets/css/file.css">');
		}
	}
}

/**
 * 서비스 안내 내부 컨텐츠 초기화
 * @alias 서비스 안내 내부 컨텐츠 초기화
 */
function initSvcInfoContents() {

	//서비스안내일때만 처리
	if ($("[id$=_svcInfo_]").not(".svc_info_ready").addClass("svc_info_ready").length == 0) {
		return;
	}
	
	//서비스 안내 브라우저 타이틀 변경
	document.title = HDMF_MENU.getMenuInfo(getBizMenuId()).menuNm + " " + mbHeader.title;

	/**[ 이용가능시간 ]******************************************************************************/
	//이용가능시간이 아닌 경우 서비스안내의 하단 버튼이 모두 비활성화되지만 버튼에 'alltime' 클래스를 지정하면 해당 버튼은 비활성화되지 않는다.
	if ($(".info2").length > 0) {
		getPossibleServiceTimeInfo().then(function(rtnVal) {
			if (!rtnVal.isAvailYn) {
				$(".info2").addClass("disabled");
				$(".info2").html('이용시간<span class="close_info">이용시간에 다시 방문해 주세요.</span>');
				$(".dialog_footer_btn").find(":button").not(".alltime").prop("disabled", true);
			} else {
				$(".dialog_footer_btn").find(":button").prop("disabled", false);
			}
			var timeTxt = rtnVal.serviceTimeTxt + getStr(rtnVal.holidayTxt);
			$(".info2").next("ul").children("li:first").text(timeTxt);
		});
	}


	/**[ 전자서명 관련 툴팁처리 ]********************************************************************/
	//전자서명
	$(".elecSignTooltip").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00091P", "elecSignTooltip",{"isModal":true} );
	});
	//본인인증
	$(".selfAuthTooltip").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00092P", "selfAuthTooltip",{"isModal":true} );
	});
	//추가인증 및 전자서명A
	$(".addAuthTooptipA").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00093P", "addAuthTooptipA",{"isModal":true} );
	});
	//추가인증 및 전자서명B
	$(".addAuthTooptipB").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00094P", "addAuthTooptipB",{"isModal":true} );
	});
	//추가인증 및 전자서명C(환급)
	$(".addAuthTooptipC").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00095P", "addAuthTooptipC",{"isModal":true} );
	});
	//전자서명(대출신청)
	$(".elecSignLoanTooltip").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00098P", "elecSignLoanTooltip",{"isModal":true} );
	});
	
	/**[ 기타인증 관련 툴팁처리 ]********************************************************************/
	//실손담보 가입내역 조회 인증 - 자녀등록(태아확정)
	$(".rldeCvrAuthTooltip").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00096P", "rldeCvrAuthTooltip",{"isModal":true} );
	});
	
	//본인인증(kcb)
	$(".selfAuthKcbTooltip").not(".auth_tooltip_ready").addClass("auth_tooltip_ready").click(function() {
		openLayerPopup("/bin/CM/00/HHCM00099P", "selfAuthTooltip",{"isModal":true} );
	});
}

/**
 * 전체 목록 조회 후 화면 페이징 처리를 위한 부분리스트 반환
 * @alias 전체 목록 조회 후 화면 페이징 처리를 위한 부분리스트 반환
 * @param list
 * @param page
 * @param pageVO
 * @returns
 */
function getPagingList(list, page, pageVO) {

	list = list || [];
	page = page || 1;

	if (!pageVO) {
		return list;
	}

	var listCnt = list.length;
	var pageParams = pageVO.getPageParams();
	var pageSize = pageParams.pageSize;

	var startIdx = pageSize * (page - 1);
	var endIdx   = pageSize * page;

	return list.slice(startIdx, endIdx);
}

/**
 * SNS 이미지 공유용 전체 경로 반환
 * @param imgPath {String} 이미지 컨텍스트 경로
 * @returns {String}
 */
function getImageShareUrl(imgPath) {

	var domainType = getDomainType();
	var url = "https://";

	imgPath = "/" + imgPath.replace(/^\//, "");

	if (ENV_INFO.isLocal) {
		url += getDomainUrl(domainType, "DEV");
	} else {
		url += getDomainUrl(domainType);
	}

	return url + imgPath;
}

/**
 * 원격제어앱 설치여부 체크 NATIVE 콜백함수 선언용 전역변수
 * @alias 원격제어앱 설치여부 체크 NATIVE 콜백함수 선언용 전역변수
 */
var checkRemoteControlAppInstalledCallback;

/**
 * 원격제어앱 설치여부 체크
 * @alias 원격제어앱 설치여부 체크
 * @param callback 원격제어앱 체크 후 화면 실행용 콜백
 */
function checkRemoteControlAppInstalled(callback) {

	// TODO : 금융보안원 보이스피싱사기정보 공유시스템 Vfiss API를 사용한앱 목록으로 재설정여부 확인 필요
	// as-is에서 원격제어앱 77년생 이하부터 탐지
	// 금융보안원 요청으로 인한 패키지추가
	var pkgAry = [
		  "com.teamviewer.teamviewer.market.mobile"
		, "com.teamviewer.host.market"
		, "com.teamviewer.quicksupport.market"
		, "com.anydesk.anydeskandroid"
		, "nfo.oneassist"
		, "com.rsupport.mobizen.cn"
		, "com.sand.airmirror"
		, "com.sand.airsos"
		, "com.sand.airdroid"
		, "de.im.RemoDroid"
		, "rsupport.AndroidViewer"
	];

	var birthDt = SessionData.get('ptyStDt');

	//NATIVE에서 전역으로 선언된 함수만 호출 가능하므로 함수호출을 위한 변수 선언은 전역으로 하고
	//콜백함수를 실행가능한 실제 함수 로직은 함수 내부에서 선언
	checkRemoteControlAppInstalledCallback = function(apiId, code, message, data) {

		checkRemoteControlAppInstalledCallback = undefined;	//현재 콜백은 삭제

		if (apiId == "checkRemoteControlAppInstalled") {
			//alert(apiId+ " " +code + " message : "+message+" json:"+data);
			var packageList = "";
			if (!isNull(data.packages) && data.packages.length > 0) {
				for(var i in data.packages){
					if (!data.packages[i].isDeleted) {
						packageList += "," + data.packages[i].name;
					}
				}
			}

			packageList = packageList.replace(/^,/, "");

			//미삭제 패키지가 있을 경우 서버 로그 생성 후 체크함수 재호출
			if (packageList.length > 0) {
				//서버로그 생성
				doRequest("HHZZ9200M03I", {
					pkgList : packageList
				}, {
					responseFunction : function(tranId, res) {
						var msg = "현재 원격지원앱이 모두 삭제되지 않았습니다.<br>"
								+ "업무 진행을 원하시는 경우, [확인] 버튼을 누른 뒤, 하단의 '앱 삭제 방법 안내'를 확인하여, 앱을 삭제해 주세요.<br>"
								+ "더 이상 업무 진행을 원하지 않으시면, [취소] 버튼을 눌러주세요.";
						confirmInfo(msg, function(yn) {
							if (yn == "Y") {
								//삭제되지 않은 패키지가 있을경우 체크함수 재호출
								setTimeout(function() {
									checkRemoteControlAppInstalled(callback);
								}, 1);
							} else {
								goMain();
							}
						});
					}
				});
			} else {
				executeFunction(callback);		//화면로직 수행 콜백 수행
			}
		}
	};

	var doCheck = false;
	if (!isNull(birthDt)) {
    	var age = calcFullAge(birthDt);

    	//if (age > 44 && ENV_INFO.isAndroidApp) {
    	if (ENV_INFO.isAndroidApp) {
    		doCheck = true;
    		callNative("checkRemoteControlAppInstalled", {packageNames:pkgAry}, "checkRemoteControlAppInstalledCallback");
    	}
	}

	if (!doCheck) {
		executeFunction(callback);
	}
}

/**
 * @alias 파일 경로에서 확장자 반환
 * @param path
 * @returns
 */
function getFileExtFromPath(path) {
	path = path.replace(/\\/g, "/");
	var pathToken = path.split("/");
	pathToken = pathToken[pathToken.length - 1];
	if (pathToken.indexOf(".") >= 0) {
		return pathToken.substring(pathToken.lastIndexOf(".") + 1);
	} else {
		return null;
	}
}

/**
 * @alias 파일 경로에서 파일명 반환
 * @param path
 * @param extInclude ?{Boolean} 파일명 추출시 확장자를 포함할지 여부. true: 포함, false: 포함하지않음(default : true)
 * @returns
 */
function getFileNmFromPath(path, extInclude) {

	extInclude = getBoolean(extInclude, true);

	path = path.replace(/\\/g, "/");
	var pathToken = path.split("/");
	pathToken = pathToken[pathToken.length - 1];

	if (!extInclude) {
		if (pathToken.indexOf(".") >= 0) {
			pathToken = pathToken.substring(0, pathToken.lastIndexOf("."));
		}
	}

	return pathToken;


}



/**
 * @alias 재테크 BTI SNS공유
 */
function openInvestTechBTIShareSnsPopup() {
	
	//openShareSnsPopup(title, description, imageUrl, shareMenuId, shareViewNm, param, useKakaoBtn, kakaoBtnNm)		
	
	openShareSnsPopup("[현대해상] 성격으로 알아보는 나의 돈 모으는 유형은?"   , "", getImageShareUrl("/assets/images/mbti/sns_mbti_rich.png"), "100551", "", null, true, "테스트 하러가기");
	
}

/**
 * @alias 재테크 BTI SNS공유
 */
function openInvestTechBTIRsltShareSnsPopup() {
	var txtTitle = $(".my_kind>h2").text();
	openShareSnsPopup("[현대해상] 나의 돈 모으는 유형은 '"+txtTitle+"'입니다.", "", getImageShareUrl("/assets/images/mbti/sns_mbti_rich.png"), "", getCurViewNm(), null, true, "테스트 결과보기");
}


/**
 * @alias 타로 BTI SNS공유
 */
function openTarotBTIMainShareSnsPopup() {
	openShareSnsPopup("[현대해상] 내 성격 타로 카드로 알아보는 나의 재물운은?", "", getImageShareUrl("/assets/images/mbti/sns_mbti_tarot.png"), "100552", "", null, true, "테스트 하러가기");
}

/**
 * @alias 타로 BTI SNS공유
 */
function openTarotBTIShareSnsPopup() {
	var txtTitle = $(".my_kind>h2").text();
	openShareSnsPopup("[현대해상] 나의 카드는 '"+txtTitle+"'입니다.", "", getImageShareUrl("/assets/images/mbti/sns_mbti_tarot.png"), "", getCurViewNm(), null, true, "타로카드 해석보기");
}

/**
 * @alias 설치페이지 이동
 */
function goToInstallPage(){
	if( ENV_INFO.isApp || ENV_INFO.isMobile ){
		alertInfo("모바일 브라우저는 통합설치를 지원하지 않습니다.");
	}else{
		goMenu('101252');
	}
}

/**
 * @alias goMenu, goView, goStep 등의 함수로 이동할 페이지의 내부의 goBack 함수 수행시의 동작을 위한 목적지 정보를 생성
 * @param param {Object} 페이지 호출시 필요한 파라메터
 * @param returnParam {Object} 페이지 리턴시 돌려받을 파라메터
 */
function makeGoBackReturnInfo(param, returnParam) {
	param       = param || {};
	returnParam = returnParam || {};
	
	param["returnViewNm"] = getCurViewNm();
	param["returnMenuId"] = getBizMenuId();
	param["returnParam"]  = JSON.stringify(returnParam);
	
	return param;
}

/**
 * @alias 뒤로가기 버튼 초기화
 * @param returnViewNm {String} 뒤로가기시 이동할 view. 화면 로드시 받은 파라메터로 세팅 ${param.returnViewNm}
 * @param returnMenuId {String} 뒤로가기시 이동할 menuId. 화면 로드시 받은 파라메터로 세팅 ${param.returnMenuId}
 * @param returnParam {String} 뒤로가기시 전달할 param. 화면 로드시 받은 받은 파라메터로 세팅 ${param.returnParam} 
 * @sample initBackButton('${param.returnViewNm}', '${param.returnMenuId}', '${param.returnParam}');
 */
function initBackButton(returnViewNm, returnMenuId, returnParam) {
	
	//returnViewNm, returnMenuId 둘다 없을 경우 화면내 이전버튼 찾아 이동
	if (isNull(returnViewNm) && isNull(returnMenuId)) {
		//goBack 기본동작 수행
		/*
		//화면내에 goBack 함수가 선언되어 있지 않은 경우에는 이전버튼 클릭이벤트를 goBack함수 동작으로 지정
		if (typeof window["goBack"] !== "function") {
			window["goBack"] = function() {
				var prevBtn;
				//화면에 보이는 이전버튼 찾음
				$(".fixed_btm_btns").find("button:visible").each(function(k, v) {
					if ($(v).text() == "이전") {
						prevBtn = $(v);
						return false;
					}
				});
				//이전버튼이 있으면 이전버튼 이벤트 수행
				if (prevBtn) {
					prevBtn.click();
				}
				//이전버튼이 없으면 메인으로 이동
				else {
					goMain();
				}
			};
		}
		*/
	}
	//returnViewNm, returnMenuId 둘중 하나가 있을 경우 함수 분기처리
	else  {
		window["goBack"] = function() {
			returnParam = returnParam || "{}";
			returnParam = JSON.parse(returnParam);
			
			//returnViewNm, returnMenuId 둘다 있을 경우 goStepPage함수를 이용하여 이동
			if (!isNull(returnViewNm) && !isNull(returnMenuId)) {
				goStepPage(returnViewNm, returnMenuId, returnParam);
			}
			//returnViewNm 만 있을 경우 goView함수를 이용하여 이동
			else if (!isNull(returnViewNm)) {
				goView(returnViewNm, returnParam);
			}
			//returnMenuId 만 있을 경우 goMenu함수를 이용하여 이동
			else if (!isNull(returnMenuId)) {
				goMenu(returnMenuId, returnParam);
			}
		}
	}
}

/**
 * @alias 메뉴의 특정 단계로 이동
 */
function goStepPage(url, pMenuId, param){
	
	var curMenuId =  pMenuId;
	if(isNull(pMenuId)){		
		curMenuId = getParentMenuId() || getMenuId();
	}
	
	var paramData = param || {};
	paramData._PARENT_MENU_ID_ = curMenuId;
	paramData.pMenuId = curMenuId;
	paramData.sysInfoCheck = true;
	
	HDMF.goView(url, paramData);
}


/**
 * @alias 영문홈페이지 여부 판단(true:영문, false:국문)
 */
function isEngSite() {
	//필요시 조건 추가
	if (getDomainType() == "HH" && getBizMenuId().substring(0, 2) == "90") {
		return true;
	} else {
		return false;
	}
}

/**
 * @alias 한글단어가 자음으로 끝나는지 판단(true:자음으로끝남, false:자음으로 끝나지 않음)
 */
function isKorConsonantEnded(word) {
	if (typeof word !== "string") {
		return false;
	}

	var lastUnicode = word.charCodeAt(word.length - 1);

	//자음만으로 끝남 ㄱ~ㅎ
	if (lastUnicode >= 12593 && lastUnicode <= 12622) {
		return true;
	}
	//완성형 한글 범위가 아님
	else if (lastUnicode < 44032 || lastUnicode > 55203) {
		return false;
	}
	//완성형 한글 단어 일때 받침이 포함되는지 판단
	else {
		return (lastUnicode - 44032) % 28 != 0;
	}
}

/**
 * @alias 앱 리뷰 호출
 */
function appReview(){
	if( ENV_INFO.isApp ){
		if( ENV_INFO.isAndroidApp ){
			window["Android"]["appReview"]();
		}else {
			window.webkit.messageHandlers["appReview"].postMessage("");
		}
	} 
	/*else {
		alert("모바일앱 에서만 호출 가능합니다.");
	}*/
	
}

/**
 * @alias 랜딩페이지용 본인인증 팝업 호출
 * @param options {Object} 본인인증 옵션
 * <pre>
 *  - signType {String|Array} 인증수단. 'kakaopay,'mobileCert' 지정가능. (default : 'default')
 *  - title {String} 팝업 제목
 *  - callback {Function} 인증종료후 실행될 함수
 *  - chkPtyYn {String} 당사자체크수행할지 여부 (Y/N). (default : 'Y')
 * </pre>
 */
function openLandingSelfAuthPopup(options) {
	
	if( !window.HDMF_CERT ){
		loadScript("cert");
	}
	
	var defaultSignType = ["kakao","mobileCert"];	// 인증수단 요청목록
	
	options = options || {};
	
	var signType = getStr(options.signType, "default");
	if (signType == "default") {
		signType = defaultSignType;
	} else {
		if (defaultSignType.indexOf(signType) >= 0) {
			signType = [signType];
		}
	}
	
	if (!signType) {
		alertInfo("유효한 인증수단이 아닙니다.");
		return;
	}
	
	var param = {
		signType : signType,
		title    : getStr(options.title),
		chkPtyYn : getStr(options.chkPtyYn),
	};
	
	//인증후 실행될 콜백
	var callback = function(rtnObj) {
		
		//결과가 내려오지 않거나 X버튼으로 닫은경우 실패로 전달
		if (!rtnObj || rtnObj == "X") {
			rtnObj = {
				resultCd : "F",
			}
		}
		
		executeFunction(options.callback, [rtnObj]);
	}
	
	openLayerPopup("/bin/CM/06/HHCM06000P", "landingSelfAuthPop", {
		data     : param,
		callback : callback
	});
}


/**
 * @alias 랜딩페이지용 본인인증 팝업 호출
 * @param options {Object} 본인인증 옵션
 * <pre>
 *  - signType {String|Array} 인증수단. 'kakaopay,'mobileCert' 지정가능. (default : 'default')
 *  - title {String} 팝업 제목
 *  - callback {Function} 인증종료후 실행될 함수
 *  - chkPtyYn {String} 당사자체크수행할지 여부 (Y/N). (default : 'Y')
 * </pre>
 */
function openLandingSelfAuthBirthPopup(options) {
	
	if( !window.HDMF_CERT ){
		loadScript("cert");
	}
	
	var defaultSignType = ["kakao","mobileCert"];	// 인증수단 요청목록
	
	options = options || {};
	
	var signType = getStr(options.signType, "default");
	if (signType == "default") {
		signType = defaultSignType;
	} else {
		if (defaultSignType.indexOf(signType) >= 0) {
			signType = [signType];
		}
	}
	
	if (!signType) {
		alertInfo("유효한 인증수단이 아닙니다.");
		return;
	}
	
	var param = {
		signType : signType,
		title    : getStr(options.title),
		chkPtyYn : getStr(options.chkPtyYn),
	};
	
	//인증후 실행될 콜백
	var callback = function(rtnObj) {
		
		//결과가 내려오지 않거나 X버튼으로 닫은경우 실패로 전달
		if (!rtnObj || rtnObj == "X") {
			rtnObj = {
				resultCd : "F",
			}
		}
		
		executeFunction(options.callback, [rtnObj]);
	}
	
	openLayerPopup("/bin/CM/06/HHCM06001P", "landingSelfAuthPop", {
		data     : param,
		callback : callback
	});
}

/**
 * 카카오 인앱 브라우저
 * @returns {Boolean}
 */
function isKakaoBrowser() {
	if (navigator.userAgent.toLowerCase().indexOf("kakaotalk") >= 0) {
		return true;
	} else {
		return false;
	}
}

/**
 * @alias 카카오 인앱 브라우저 닫기
 */
function returnToKakao() {
	// 카카오브라우저인경우 인앱브라우져 닫기
	if (isKakaoBrowser()) {
		if (ENV_INFO.isIOS) {
			location.href = "kakaoweb://closeBrowser";
		} else{
			location.href = "kakaotalk://inappbrowser/close";
		}
	} else {
		goMain();
	}
}

/**
 * @alias 자주 하는 질문(FAQ) 레이어 열기
 * @param _faqCat : FAQ 구분코드
 *  	  _lclsCd : 대분류 코드
 *  	  _mclsCd : 중분류 코드
 * @param menuId
 */
function fn_openFaqPopup(_faqCat, _lclsCd, _mclsCd) {
    openLayerPopup("bin/CO/CO/HHCOCO203P", "faqPopup", {data:{faqCat:_faqCat, lclsCd:_lclsCd,mclsCd:_mclsCd},isModal:true});
}

/**
 * @alias 넘겨받은 문자열을 역순으로 반환
 * @param v
 * @returns {String}
 */
function reverseString(v) {
	if (isNull(v)) {
		return "";
	}
	var arr = v.split("");
	var result = "";
	
	while (arr.length > 0) {
		result += arr.splice(arr.length - 1, 1);
	}
	
	return result;
}

/**
 * @alias 메뉴아이디가 다르지만 VIEW가 동일한 메뉴 페이지 이동처리를 위한 함수
 * @param view
 * @param menuId
 */
function goMenuSameView(view, menuId) {
	goStepPage(view, menuId, {_MENU_ID_:menuId, beforeParams : "_PARENT_MENU_ID_=" + menuId + "&_MENU_ID_=" + menuId + "&sysInfoCheck=true"})
}

/**
 * @alias Google 태깅을 위한 변수세팅(메뉴, 카테고리 정보 등)
 * @param menuId
 */
function getTaggingInfo(reqMenuId) {
	try {
		var _menuId;
		if(reqMenuId == null || reqMenuId == "") {
			_menuId = getBizMenuId();
		} else {
			_menuId = reqMenuId;
		}
		var _menuNm 		= HDMF_MENU.getMenuInfo(_menuId).menuNm;	// 메뉴명
		var _curView 		= _HDMF_VIEW_INFO_.curView;					// 현재페이지 
		var _category1		= "";										// 메뉴명(Depth1)
		var _category2		= "";										// 메뉴명(Depth2)
		var _categoryList 	= HDMF_MENU.getMenuLocalNavList(_menuId);	// 메뉴정보
		var _inpath			= SessionData.get('inpath');
		var _loginType		= SessionData.get('loginType');
		var _loginTypeText  = "";
		
		if(_categoryList.length > 0) {
			_category1 = _categoryList[0].menuNm;
		}
		if(_categoryList.length > 1) {
			_category2 = _categoryList[1].menuNm;
		}
		
		// 로그인 타입 변환(백도어제외)
		if(_loginType != null && _loginType != "" && _loginType != "BD") {
			switch( _loginType ){
				case "KA"	:
				case "KK" 	: _loginTypeText = "kakao";		break;
				case "NA" 	: _loginTypeText = "naver";		break;
				case "AC" 	: _loginTypeText = "public";	break;
				case "FC" 	: _loginTypeText = "financial";	break;
				case "MC" 	: _loginTypeText = "mobile";	break;
				case "SM" 	: _loginTypeText = "simple";	break;
				case "FA" 	: _loginTypeText = "face";		break;
				default 	: _loginTypeText = "";			break;
			}
		} 
	     
		var _tagMap = {
			menuId		:_menuId,			// 메뉴ID
			menuNm		:_menuNm,			// 메뉴명
			curView		:_curView,			// 현재페이지정보
			category1	:_category1,		// 메뉴명(Depth1)
			category2	:_category2,		// 메뉴명(Depth2)
			inpath		:_inpath,			// inpath
			loginType	:_loginTypeText		// loginType(변환된 값)
		};
	} catch(e) {
		return null;
	}
	
	return _tagMap;
}

/**
 * @alias 개인정보조회 이력 저장
 */
function Compliance() { 
	var _guiNm = getCurViewNm();
	_guiNm = _guiNm.substring(_guiNm.lastIndexOf("/") + 1);	// 화면명
	
	var singleYn = "N";
	var multiYn  = "N";
	var complianceVO    = {};
	var complianceList  = [];
	
	/**
	 * 단건데이터 세팅.<br>
	 * 파라메터를 1개 지정할 경우 json object 로 간주하고 2개일 경우 key, value로 간주한다.<br>
	 * ex) set({inagNo : "LXXXXXXXX"});<br>
	 * ex) set("inagNo", "LXXXXXXXX");
	 * @alias 단건데이터 세팅 
	 * @param data 개인정보항목
	 * <pre>
	 * custNm : 고객명
	 * polhldrNm : 계약자명
	 * insrdNm : 피보험자명
	 * insdCrrNm : 가입경력인정자명
	 * polhldrRegNo : 계약자주민번호
	 * insrdRegNo : 피보험자주민번호
	 * insdCrrRegNo : 가입경력인정자주민번호
	 * drvrNo : 운전면허번호
	 * passNo : 여권번호
	 * telNo : 전화번호. telNo1, telNo2, telNo3 각각 지정가능. 
	 * mpNo : 휴대전화번호. mpNo1, mpNo2, mpNo3 각각 지정가능. 
	 * hmAddr : 자택주소. addrZipKorHome, addrAmsvgAddrKorHome, addrOthsAddrKorHome 각각 지정가능.
	 * coAddr : 직장주소. addrZipKorWork, addrAmsvgAddrKorWork, addrOthsAddrKorWork 각각 지정가능.
	 * email : 이메일. elecAddr, elecAddrDomain 각각 지정가능.
	 * autoAcntCd : 자동이체계좌
	 * loanAcntCd : 대출지급계좌
	 * cardNo : 신용카드번호
	 * inagNo : 계약번호
	 * carNo : 차량번호
	 * remrk : 비고
	 * telNo1 : 전화번호1
	 * telNo2 : 전화번호2
	 * telNo3 : 전화번호3
	 * mpNo1 : 휴대폰번호1
	 * mpNo2 : 휴대폰번호2
	 * mpNo3 : 휴대폰번호3
	 * elecAddr : 이메일_ID
	 * elecAddrDomain : 이메일_도메인
	 * addrZipKorHome : 한글_자택_우편번호
	 * addrAmsvgAddrKorHome : 한글_자택_행정동
	 * addrOthsAddrKorHome : 한글_자택_기타주소
	 * addrZipKorWork : 한글_직장_우편번호
	 * addrAmsvgAddrKorWork : 한글_직장_행정동
	 * addrOthsAddrKorWork : 한글_직장_기타주소
	 * </pre>
	 */
	var set = function() {
		
		if (arguments.length == 0) {
			return;
		}
		if (arguments.length >= 2) {
			singleYn = "Y";
			if (!isNull(arguments[0]) && !isNull(arguments[1])) {
				complianceVO[arguments[0]] = arguments[1];
			}
		} else if (typeof argument[0] == "object") {
			singleYn = "Y";
			var data = arguments[0];
			data["saveCat"] = "S";
			data["guiNm"  ] = _guiNm;
			complianceVO = data;
		} else {
			return;
		}
	};
	
	/**
	 * @alias 다건 데이터 추가
	 * 파라메터를 1개 지정할 경우 json object 로 간주하고 2개 이상 경우 key, value, newYn으로 간주한다.<br>
	 * ex) add({inagNo : "LXXXXXXXX"});			//넘어온 object로 새로운 데이터 row 생성<br>
	 * ex) add("inagNo", "LXXXXXXXX", true);	//새로운 데이터 row 생성 후 해당 row에 컬럼추가<br>
	 * ex) add("inagNo", "LXXXXXXXX");			//마지막 row에 컬럼추가<br>
	 * @param data 개인정보항목
	 * <pre>
	 * custNm : 고객명
	 * polhldrNm : 계약자명
	 * insrdNm : 피보험자명
	 * insdCrrNm : 가입경력인정자명
	 * polhldrRegNo : 계약자주민번호
	 * insrdRegNo : 피보험자주민번호
	 * insdCrrRegNo : 가입경력인정자주민번호
	 * drvrNo : 운전면허번호
	 * passNo : 여권번호
	 * telNo : 전화번호. telNo1, telNo2, telNo3 각각 지정가능. 
	 * mpNo : 휴대전화번호. mpNo1, mpNo2, mpNo3 각각 지정가능. 
	 * hmAddr : 자택주소. addrZipKorHome, addrAmsvgAddrKorHome, addrOthsAddrKorHome 각각 지정가능.
	 * coAddr : 직장주소. addrZipKorWork, addrAmsvgAddrKorWork, addrOthsAddrKorWork 각각 지정가능.
	 * email : 이메일. elecAddr, elecAddrDomain 각각 지정가능.
	 * autoAcntCd : 자동이체계좌
	 * loanAcntCd : 대출지급계좌
	 * cardNo : 신용카드번호
	 * inagNo : 계약번호
	 * carNo : 차량번호
	 * remrk : 비고
	 * telNo1 : 전화번호1
	 * telNo2 : 전화번호2
	 * telNo3 : 전화번호3
	 * mpNo1 : 휴대폰번호1
	 * mpNo2 : 휴대폰번호2
	 * mpNo3 : 휴대폰번호3
	 * elecAddr : 이메일_ID
	 * elecAddrDomain : 이메일_도메인
	 * addrZipKorHome : 한글_자택_우편번호
	 * addrAmsvgAddrKorHome : 한글_자택_행정동
	 * addrOthsAddrKorHome : 한글_자택_기타주소
	 * addrZipKorWork : 한글_직장_우편번호
	 * addrAmsvgAddrKorWork : 한글_직장_행정동
	 * addrOthsAddrKorWork : 한글_직장_기타주소
	 * </pre>
	 */
	var add = function() {
		if (arguments.length == 0) {
			return;
		}
		if (arguments.length >= 2) {
			multiYn = "Y";
			var newYn = getBoolean(arguments[2], false);
			if (complianceList.length == 0) {	//목록이 비었으면 파라메터 상관없이 신규
				newYn = true;
			}
			if (newYn) {
				var data = {};
				data["saveCat"   ] = "M";
				data["guiNm"     ] = _guiNm;
				data[arguments[0]] = arguments[1];
				complianceList.push(data);
			} else {
				complianceList[complianceList.length - 1][arguments[0]] = arguments[1];
			}
		} else if (typeof argument[0] == "object") {
			multiYn = "Y";
			var data = arguments[0];
			data["saveCat"] = "M";
			data["guiNm"  ] = _guiNm;
			complianceList.push(data);
		} else {
			return;
		}
	};
	
	/**
	 * @alias 개인정보조회 로그생성
	 */
	var log = function () {
		
		var reqData = {};
		if (singleYn == "Y") {
			reqData["singleYn"]     = "Y";
			reqData["complianceVO"] = complianceVO;
		}
		if (multiYn == "Y") {
			reqData["multiYn"]        = "Y";
			reqData["complianceList"] = complianceList;
		}
		if (singleYn == "Y" || multiYn == "Y") {
			doRequest("HHZZ9100M01I", reqData, {
				responseFunction : dummyFunction,
				isIndicator      : false,
				isShowMessage    : false,
			});
		}
	};
	
	return {
		set : set,
		add : add,
		log : log,
	}
}

/**
 * @alias 휴대폰 약관 동의 외부 링크 오픈
 * @param n
 */
function openMobileTermAgreeUrl(n) {
	var url = getStr(mobileTermAgreeUrl[n]);
	
	if( ENV_INFO.isApp ){
		callNative("openURL", {url:url});
	}else if( ENV_INFO.isMobile ){
		window.open(url,"_blank");
	}else{
		var width = 400;
		var height = 600;
		var options = "";
		options += "width=" + width + "px,";
		options += "height=" + height + "px,";
		options += "top=" + (($(window).height()-height)/2) + "px,";
		options += "left=" + (($(window).width()-width)/2) + "px,";
		options += "toolbar=no,menubar=no,scrollbars=no,titlebar=no,location=no,resizable=no";
		
		window.open(url, "mobileCertOpenTermsAgreePopup"+n, options);
	}
}


/* 다국어 처리를 위해 추가 2026.10 */
function getEmoniMsg(type){
	
	var lang ="ko";
	if ($("#ipt_lang").length > 0){
		lang = $("#ipt_lang").val();
	}
	var msgMap = {
			"01" : {
				  "ko": "는(은) 필수입력 항목입니다.",
				  "en": "영문1",
				  "zh": "중문1",
				  "vi": "베트남1"
			     },
			"02" : {
				  "ko": "는(은)",
				  "en": "영문2",
				  "zh": "중문2",
				  "vi": "베트남2"
			     },
			"03" : {
				  "ko": "자리 이상 입력하십시오.",
				  "en": "영문3",
				  "zh": "중문3",
				  "vi": "베트남3"
			     },
			"04" : {
				  "ko": "입력 정보 확인 부탁드립니다<br/>한글/영문 2자 이상, 한글성명 공백값 입력 불가",
				  "en": "Please verify the entered information At least 2 Korean/English characters; Korean names cannot include spaces",
				  "zh": "请确认输入信息 韩文/英文需至少2个字符，不能输入韩文姓名的空格值",
				  "vi": "Vui lòng kiểm tra thông tin nhập liệu. Tiếng Hàn/Anh phải có ít nhất 2 ký tự, không thể nhập giá trị khoảng trống của tên tiếng Hàn."
			     },
			"05" : {
				  "ko": "필수 동의서에 모두 동의하지 않으시면 <br/>서비스를 이용할 수 없습니다.",
				  "en": "If you do not agree to all the mandatory consent forms, you will not be able to use the service.",
				  "zh": "如果您不同意所有必填同意书，则无法使用本服务",
				  "vi": "Nếu bạn không đồng ý với tất cả các thỏa thuận bắt buộc, bạn không thể sử dụng dịch vụ này."
			     },
			"06" : {
				  "ko": "에 동의해 주세요.",
				  "en": "영문6",
				  "zh": "중문6",
				  "vi": "베트남6"
			     },
			"07" : {
				  "ko": "휴대전화 본인인증을 위한 필수 동의서에 모두 동의하지 않으시면<br/>서비스를 이용할 수 없습니다.",
				  "en": "If you do not agree to all the mandatory consent forms, you will not be able to use the service.",
				  "zh": "如果您不同意所有必填同意书，则无法使用本服务",
				  "vi": "Nếu bạn không đồng ý với tất cả các thỏa thuận bắt buộc, bạn không thể sử dụng dịch vụ này."
			     }
	};
	return msgMap[type][lang] || "";
	
}

/**
 * @alias 콜백 빈함수 지정용 dummyFunction
 */
function dummyFunction() {};

/**
 * @alias UI에서 사용할 데이터를 보관하는 전역 객체
 */
var uivo = {};

