/*************************************************************************
 * 파  일  명    : biz-common.js
 * 작  성  일    : 2016. 03. 08
 * 작  성  자    : 최재헌
 * 프로그램 용도 : 업무공통 클랙스 및 함수 선언
 * 수 정 내 용   :
 * 2016.03.14 최재헌
 * loadStatue : 로딩바 표시여부 변수 추가
 * getJson() : Json 데이터를 호출해서 결과를 CallBack 에 돌려줌
 * 2016.03.17 이희찬 휴대전화 본인인증용 인증번호 함수 추가 : sendCrtfNo()
 * 2016.03.21 이희찬 고객 본인인증 정보를 저장 함수 추가 : registerCustCrtfInfo()
 * 2016.03.24 최재헌 SMS 발송 함수 추가 : sendSMS()
 * 2016.04.15 최재헌 코드조회 함수 추가 : getCode()
 * 2016.04.18 최재헌 첨부파일 저장 추가 : sendAttachedFiles()
 * 2016.04.21 최재헌 웹접속로그 저장 추가 :  saveWebCnoLog()
 * 2016.04.22 이희찬 주민등록번호를 조건으로 고객정보조회 함수 추가 : getCustNo()
 * 2016.04.26 최재헌 미리보기 이미지저장 추가 : previewAttachedFile()
 * 			  				  EDMS 파일 전송 추가 : sendEDMS()
 * 2016.05.09 이희찬 출력공통함수 추가 : printOZ()
 * 2016.05.10 최재헌 통합검색함수 추가 : getTotalSerch()
 * 							  자동완성함수 추가 : getAutoWord()
 * 							  인기검색어 조회함수 추가 : getPopWord()
 * 2016.05.14 최재헌 보험설계 메뉴 클릭 이동함수 추가 : insplGo()
 * 2016.05.21 최재헌 페이지블럭 생성함수 추가 : setPaging2()
 *************************************************************************/
/*************************************************************************
 * bizCommon 변수 정의 ******************************************************
 * loadStatue : 로딩바 표시여부UlBURVNU
 *
 * bizCommon 함수 정의 ******************************************************
 * getJson() : Json 데이터를 호출해서 결과를 CallBack 에 돌려줌
 * sendCrtfNo() : 휴대전화 본인인증용 인증번호를 요청
 * setCustCrtfInfo() : 고객 본인인증 정보를 저장
 * sendSMS() : SMS 발송
 * getCode() : 코드조회
 * sendAttachedFiles() : 첨부파일 저장
 * saveWebCnoLog()	: 웹접속로그 저장
 * getCustNo()	:	고객정보 조회
 * previewAttachedFile() : 미리보기 이미지 저장
 * sendEDMS() : EDMS 파일 전송
 * printOZ() : OZ를 통한 출력
 * getTotalSerch() : 통합검색 조회함수(차명검색/직업검색)
 * getAutoWord()	: 자동완성함수
 * getPopWord()		: 인기검색어조회
 * insplGo()		: 보험설계 메뉴 클릭 이동함수
 * setPaging2()		: 페이지블럭 생성함수 추가
 * bizCommon 서비스 정의 *****************************************************
 *
 *************************************************************************/
var bizCommon = function(){	//업무공통 클랙스
	if(!(this instanceof arguments.callee)){
		return new bizCommon();
	}
	var loadStatue = true;	//로딩바 표시여부 변수
	//로딩바 표시여부 조회
	this.getLoadStatue = function(){
		return loadStatue;
	};
	//로딩바 표시여부 설정
	this.setLoadStatue = function(statue){
		loadStatue = statue;
	};
};

/****************************************************************
 * 고객 본인인증 정보를 저장
 * @param crtfDvn
 * @param nextCt
 * @param nextPagefind
 * @param paramHeader
 * @param paramBody
 ****************************************************************/
bizCommon.prototype.registerCustCrtfInfo	=	function(paramBody, callBack, errorCallBack){
	// XSS 체크
	if(!util.xss.chkParam(paramBody)) return false;
	var sUrl = '/cmcom/cert-service.json';
	!_.isEmpty(paramBody["dvn"]) ?  paramBody["dvn"].indexOf("FINCERT") > 0 ? sUrl = "/cmcom/fincert-service.json" : false : false;
	// Json 전송을 위해서 스트일 형태로 변환
	var inputData	=	JSON.stringify(paramBody);
	// 인증서비스 호출
	$.ajax(	{type			:	'POST'
			,async			:	true
			,url			:	sUrl
			,data			:	inputData
			,dataType		:	"json"
			,contentType	:	"application/json;charset=utf-8"
			,beforeSend : function(xhr){
									if (bizCommon.getLoadStatue()){
										util.loader.start();
									}
			}
			,success		:	function(resultData){
									if(typeof callBack == "function"){
										callBack(resultData);
									}
								}
			,error			:	function(resultData){
									if(resultData == null){
										util.alert("본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.");
									}
									else{
										if(typeof errorCallBack == "function"){
											resultData.rMsg	=	"본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.";
											errorCallBack(resultData);
										}else{
											location.reload();
										}
									}
								}
			,complete		:	function(xhr, textStatus){
									if (bizCommon.getLoadStatue()){
										util.loader.end();
									}
								}
	});
};

/****************************************************************
 * 고객 서명 포맷 인증 후 부인방지 정보를 저장(제출용)
 * @param paramHeader
 * @param paramBody
 * @param callBack
 * @param errorCallBack
 ****************************************************************/
bizCommon.prototype.registerCustCrtfSign	=	function(paramBody, callBack, errorCallBack){
	// XSS 체크
	if(!util.xss.chkParam(paramBody)) return false;
	// Json 전송을 위해서 스트일 형태로 변환
	var inputData	=	JSON.stringify(paramBody);
	// 인증서비스 호출
	$.ajax(	{type			:	'POST'
			,async			:	true
			,url			:	'/cmcom/sign-service.json'
			,data			:	inputData
			,dataType		:	"json"
			,contentType	:	"application/json;charset=utf-8"
			,success		:	function(resultData){
									if(typeof callBack == "function"){
										callBack(resultData);
									}
								}
			,error			:	function(resultData){
									if(resultData == null){
										util.alert("본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.");
									}
									else{
										if(typeof errorCallBack == "function"){
											resultData.rMsg	=	"본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.";
											errorCallBack(resultData);
										}
									}
								}
			,complete		:	function(xhr, textStatus){
									if (bizCommon.getLoadStatue()){
										util.loader.end();
									}
								}
	});
};

/****************************************************************
 * 고객 서명 포맷 인증 후 부인방지 정보를 저장
 * @param paramHeader
 * @param paramBody
 * @param callBack
 * @param errorCallBack
 ****************************************************************/
bizCommon.prototype.registerOnlyCustCrtfSign	=	function(paramHeader, paramBody, callBack, errorCallBack){
	// XSS 체크
	if(!util.xss.chkParam(paramBody)) return false;
	var postData	=	{header	:	paramHeader
						,body	:	paramBody
						,domain	:	document.domain};
	// Json 전송을 위해서 스트일 형태로 변환
	var inputData	=	JSON.stringify(postData);
	// 인증서비스 호출
	$.ajax(	{type			:	'POST'
			,async			:	true
			,url			:	'/cmcom/only-sign-service.json'
			,data			:	inputData
			,dataType		:	"json"
			,contentType	:	"application/json;charset=utf-8"
			,success		:	function(resultData){
									if(typeof callBack == "function"){
										callBack(resultData);
									}
								}
			,error			:	function(resultData){
									if(resultData == null){
										util.alert("본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.");
									}
									else{
										if(typeof errorCallBack == "function"){
											resultData.rMsg	=	"본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.";
											errorCallBack(resultData);
										}
									}
								}
			,complete		:	function(xhr, textStatus){
									if (bizCommon.getLoadStatue()){
										util.loader.end();
									}
								}
	});
};
/****************************************************************
 * SMS를 발송하고 결과를 CallBack 에 돌려줌
 * @param hpno		휴대폰번호
 * @param message	메세지
 * @param callBack	콜백함수
 ****************************************************************/
bizCommon.prototype.sendSMS = function(hpno, message, callBack, ssn, name, errorCallback){
	var postData = {
			 hpNo	:	hpno
			,message	:	message
			,ssn		:	ssn
			,name		:	name
		};
		//Json 전송을 위해서 스트일 형태로 변환
	var inputData = JSON.stringify(postData);
	$.ajax( {
		type :'POST'
		,async :true
		,url : '/cmcom/send-SMS.json'
		,data:inputData
		,dataType :"json"
		,contentType :"application/json;charset=UTF-8"
		,beforeSend : function(xhr){
			if (bizCommon.getLoadStatue()){
				util.loader.start();
			}
		}
		,success : function(resultData){
			if(typeof callBack == "function"){
				callBack(resultData);
			}
		}
		,error : function(xhr, textStatus) {
			util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function(){
				if(!!errorCallback && typeof errorCallback == "function"){
					errorCallback();
				}
			});
		}
		,complete : function(xhr, textStatus) {
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
		}
	});
};

/****************************************************************
 * UMS를 발송하고 결과를 CallBack 에 돌려줌
 * @param postData	휴대폰번호
 * @param callBack	콜백함수
 * @param errorCallback	에러콜백함수
 ****************************************************************/
bizCommon.prototype.sendUMS = function(postData, callBack, errorCallback){

	var inputData = JSON.stringify(postData);

	$.ajax( {
		type :'POST'
		,async :true
		,url : '/cmcom/send-ums.json'
		,data: inputData
		,dataType :"json"
		,contentType :"application/json;charset=UTF-8"
		,beforeSend : function(xhr){
			if (bizCommon.getLoadStatue()){
				util.loader.start();
			}
		}
		,success : function(resultData){
			if(typeof callBack == "function"){
				callBack(resultData);
			}
		}
		,error : function(xhr, textStatus) {
			util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function(){
				if(!!errorCallback && typeof errorCallback == "function"){
					errorCallback();
				}
			});
		}
		,complete : function(xhr, textStatus) {
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
		}
	});
};

/****************************************************************
 * 첨부파일 저장
 * @param formId				폼아이디
 * @param validType				validation check type(이미지:img, 문서:doc)
 * @param successCallback		성공콜백함수
 * @param errorCallback			에러콜백함수
 * @param beforeErrorCallback	업로드전 에러 콜백함수
 ****************************************************************/
bizCommon.prototype.sendAttachedFiles = function(formId, validType, successCallback, errorCallback, beforeErrorCallback){
	$(formId).ajaxForm({
		dataType : "json",
		beforeSubmit : function(data, form, option){
			var isValid = true;
			var fileCount = 0;
			for(var idx in data){
				if(data[idx].type=="file"){
					fileCount++;
					var uploadFile = $("#"+data[idx].name).val();
					var fileCountMsg = "";
					if(fileCount > 1){
						fileCountMsg = fileCount+"번째 ";
					}
					if(uploadFile == ""){
						if(!!beforeErrorCallback && typeof beforeErrorCallback == "function"){
							beforeErrorCallback(fileCountMsg+"첨부파일을 선택하세요.");
						}else{
							util.alert(fileCountMsg+"첨부파일을 선택하세요.");
						}
						isValid = false;
					}else{
						//validation check
						switch (validType){
						case "img":
							if(!(/png|jpe?g|gif/i).test(uploadFile)){
								if(!!beforeErrorCallback && typeof beforeErrorCallback == "function"){
									beforeErrorCallback(fileCountMsg+"첨부파일에 png, jpg, gif 만 가능합니다.");
								}else{
									util.alert(fileCountMsg+"첨부파일에 png, jpg, gif 만 가능합니다.");
								}
								isValid = false;
							}
							break;
						case "doc":
							if(!(/doc?x/i).test(uploadFile)){
								if(!!beforeErrorCallback && typeof beforeErrorCallback == "function"){
									beforeErrorCallback(fileCountMsg+"첨부파일에 워드문서 만 가능합니다.");
								}else{
									util.alert(fileCountMsg+"첨부파일에 워드문서 만 가능합니다.");
								}
								isValid = false;
							}
							break;
						case "xlsx":
							if(!(/xlsx/i).test(uploadFile)){
								if(!!beforeErrorCallback && typeof beforeErrorCallback == "function"){
									beforeErrorCallback(fileCountMsg+"첨부파일에 엑셀문서 만 가능합니다.");
								}else{
									util.alert(fileCountMsg+"첨부파일에 엑셀문서 만 가능합니다.");
								}
								isValid = false;
							}
							break;
						case "doc1":
							if(!(/doc|hwp/i).test(uploadFile)){
								if(!!beforeErrorCallback && typeof beforeErrorCallback == "function"){
									beforeErrorCallback(fileCountMsg+"첨부파일에 워드문서또는 hwp문서만 가능합니다.");
								}else{
									util.alert(fileCountMsg+"첨부파일에 워드문서또는 hwp문서만 가능합니다.");
								}
								isValid = false;
							}
							break;
						}
					}
					if(!isValid){
						break;
					}
				}
			}
			//로딩바 띄우기
			if(isValid){
				if (bizCommon.getLoadStatue()){
					util.loader.start();
				}
			}
			return isValid;
		},
		success : function(response, status){
			//업로드성공 후 처리
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
			if(typeof successCallback == "function"){
				successCallback(response);
			}
		},
		error : function(e){
			//에러 처리
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
			if(typeof errorCallback == "function"){
				errorCallback(e);
			}else{
				util.alert("파일 업로드 오류");
			}
		}
	});
};

/****************************************************************
 * 미리보기 첨부파일 저장
 * @param formId				폼아이디
 * @param successCallback		성공콜백함수
 * @param errorCallback			에러콜백함수
 ****************************************************************/
bizCommon.prototype.previewAttachedFile = function(formId, successCallback, errorCallback){
	$(formId).ajaxForm({
		dataType : "json",
		beforeSubmit : function(data, form, option){
			this.action="/cmcom/fileupload.json";
			this.method="post";
			var isValid = true;
			var fileCount = 0;
			for(var idx in data){
				if(data[idx].type=="file"){
					fileCount++;
					var uploadFile = $("#"+data[idx].name).val();
					if(uploadFile != ""){
						//validation check
						if(!(/png|jpe?g|gif/i).test(uploadFile)){
							util.alert("첨부파일에 png, jpg, gif 만 가능합니다.", function(){
								if(!!errorCallback && typeof errorCallback == "function"){
									errorCallback();
								}
							});
							isValid = false;
						}
					};
					if(!isValid){
						break;
					};
				}; //if data[idx].type=="file"
			}	// for end
			//로딩바 띄우기
			if(isValid){
				if (bizCommon.getLoadStatue()){
					util.loader.start();
				}
			}
			return isValid;
		},
		success : function(response, status){
			//업로드성공 후 처리
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
			if(typeof successCallback == "function"){
				successCallback(response);
			}
		},
		error : function(e){
			//에러 처리
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
			if(typeof errorCallback == "function"){
				errorCallback(e);
			}else{
//				console.log(JSON.stringify(e));
				util.alert("파일 업로드 오류");
			}
		}
	});
};
/****************************************************************
 * EDMS 파일 전송
 * @param formId				폼아이디
 * @param successCallback		성공콜백함수
 * @param errorCallback			에러콜백함수
 ****************************************************************/
bizCommon.prototype.sendEDMS = function(files, successCallback, errorCallback){
	var postData = {
			files	:	files
		};
		//Json 전송을 위해서 스트일 형태로 변환
	var inputData = JSON.stringify(postData);
	$.ajax( {
		type :'POST'
		,async :true
		,url : '/cmcom/sendEDMS.json'
		,data:inputData
		,dataType :"json"
		,contentType :"application/json;charset=UTF-8"
		,beforeSend : function(xhr){
			if (bizCommon.getLoadStatue()){
				util.loader.start();
			}
		}
		,success : function(resultData){
//			console.log("sendEDMS resultData : ", resultData);
			if(typeof successCallback == "function"){
				successCallback(resultData);
			}
		}
		,error : function(xhr, textStatus) {
			util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function(){
				if(!!errorCallback && typeof errorCallback == "function"){
					errorCallback();
				}
			});
		}
		,complete : function(xhr, textStatus) {
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
		}
	});
};
/****************************************************************
 * OZ 출력
 * @param ozrName		리포트 양식파일명
 * @param ozrParamVal	리포트 양식 파라메터(array) [{val:"키=값"}, {val:"키=값"}....]
 * @param odiName		ODI 명 (양식 데이터)
 * @param odiParamVal	ODI 파라메터(array) (양식 데이터 값)[{val:"키=값"}, {val:"키=값"}....]
 * @param fileName		생성될 파일명 (확장자 .pdf 필수)
 ****************************************************************/
bizCommon.prototype.printOZ = function(ozrName, ozrParamVal, odiName, odiParamVal, fileName){
	//확장자 없이 들어올 경우 확장자를 넣어준다
	if(fileName.indexOf(".") < 0){
		fileName = fileName + ".pdf";
	}
	//리포트양식 파라메터가 배열이 아닌 값으로 들어온경우 배열로 만들어준다.
    var ozrParamValArray = new Array();
    if(ozrParamVal.constructor === Array){
            ozrParamValArray = ozrParamVal;
    }else{
            ozrParamValArray.push(ozrParamVal);
    }
    //리포트양식 파라메터가 배열이 아닌 값으로 들어온경우 배열로 만들어준다.
    var odiParamValArray = new Array();
    if(odiParamVal.constructor === Array){
            odiParamValArray = odiParamVal;
    }else{
            odiParamValArray.push(odiParamVal);
    }
	var param = {
			  ozrName : ozrName
			, ozrParamVal : ozrParamValArray
			, odiName : odiName
			, odiParamVal : odiParamValArray
			, fileName : fileName
	};
	//파라메터를 전달할 폼객체 생성
	var $form = document.createElement("form");
	$("body").append($form);
	//폼설정
	$form.method = "POST";
	//장기일 경우 마크애니 뷰어의 데이터 제한에 따라 HTML5뷰어를 띄운다.
	if( ozrName.indexOf("LTR") > -1)
	{
	  $form.action = ozServer + "/ozwebroot/sample_svg_pc.jsp";
	}
	else
	{
	  $form.action = ozServer + "/ozwebroot/om/Markanyexport.jsp";
	}
	$form.target = "_blank";
	//리포트 양식파일명
	$input = document.createElement("input");
	$input.setAttribute("name", "ozrName");
	$input.setAttribute("value", param.ozrName);
	$form.appendChild($input);
	//리포트 양식 파라메터(array) [{val:"키=값"}, {val:"키=값"}...]
	for(var idx in param.ozrParamVal){
		$input = document.createElement("input");
		$input.setAttribute("name", "ozrParamVal");
		$input.setAttribute("value", param.ozrParamVal[idx].val);
		$form.appendChild($input);
	}
	//ODI 명
	$input = document.createElement("input");
	$input.setAttribute("name", "odiName");
	$input.setAttribute("value", param.odiName);
	$form.appendChild($input);
	//ODI 파라메터(array) (양식 데이터 값)[{val:"키=값"}, {val:"키=값"}....]
	for(var idx in param.odiParamVal){
		$input = document.createElement("input");
		$input.setAttribute("name", "odiParamVal");
		$input.setAttribute("value", param.odiParamVal[idx].val);
		$form.appendChild($input);
	}
	//생성될 파일명 확장자 .pdf 필수
	$input = document.createElement("input");
	$input.setAttribute("name", "fileName");
	$input.setAttribute("value", param.fileName);
	$form.appendChild($input);
	$form.submit();
	$($form).remove();
};
/****************************************************************
 * 통합검색
 * @param query				검색어
 * @param collection		검색구분(long_job:직업조회, auto_nm: 차명조회, 주소검색: addr_nm)
 * @param sort				정렬조건
 * @param listCount			출력건수
 * @param successCallback	성공 콜백함수
 * @param errorCallback		실패 콜백함수
 ****************************************************************/
// TODO 검색 솔루션 오픈 이후 주석 해제
bizCommon.prototype.getTotalSerch = function(query, collection, sort, listCount, successCallback, errorCallback){
	if(query == "" || query == undefined){
		return false;
	}
	var postData = {
			query		: (collection == "addr_nm")?"("+query+")|["+query+"]" : query,
			collection 	: (collection == "" || collection == undefined)?"auto_nm":collection,
			sort		: (sort == "" || sort == undefined)?"DATE":sort,
			listCount	: (listCount == "" || listCount == undefined)?"10":listCount+""
		};
	$.ajax( {
		type :'GET'
		,async :true
		,url : '/cmcom/search-json.do'
		,data:postData
		,dataType :"json"
		,contentType :"text/html;charset=UTF-8"
		,beforeSend : function(xhr){
			if (bizCommon.getLoadStatue()){
				util.loader.start();
			}
		}
		,success : function(resultData){
			if(typeof successCallback == "function"){
				successCallback(resultData);
			}
		}
		,error : function(xhr, textStatus) {
			if(typeof errorCallback == "function"){
				errorCallback(xhr, textStatus);
			}else{
				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ");
			}
		}
		,complete : function(xhr, textStatus) {
			if (bizCommon.getLoadStatue()){
				util.loader.end();
			}
		}
	});
};
/****************************************************************
 * 자동완성
 * @param query				검색어
 * @param target		검색구분(long_job:직업조회, auto_nm: 차명조회)
 * @param successCallback	성공 콜백함수
 * @param errorCallback		실패 콜백함수
 ****************************************************************/
bizCommon.prototype.getAutoWord = function(query, target, successCallback, errorCallback){
	if(query == "" || query == undefined){
		return false;
	}
	var targetNm = (target=="" || target == undefined) ? "auto_nm":target;
	var param ="convert=fw&charset=utf-8&datatype=json&query="+ encodeURIComponent(query);
	param += "&target="+ targetNm;
	//직업조회의 경우에 파라메터 추가
	if(targetNm=="long_job"){
		param += "&cachecount=200";
	}
	$.ajax( {
		 type  		 :'GET'
		,async 		 :true
		,url   		 :'/totalsearch/ark-trans.do'
		,data  		 :param
		,dataType    :"json"
		,contentType :"application/x-www-form-urlencoded"
		,success : function(resultData){
			if(typeof successCallback == "function"){
				successCallback(resultData);
			}
		}
		,error : function(xhr, textStatus) {
			if(typeof errorCallback == "function"){
				errorCallback(xhr, textStatus);
			}else{
//				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 보세요 ");
			}
		}
	});
};
/****************************************************************
 * 인기검색어
 * @param range				조회범위(day: 일별 인기검색어, week: 주별 인기검색어, month: 월별 인기검색어)
 * @param collection		검색구분(auto_nm: 자동차, long_job: 직업명)
 * @param successCallback	성공 콜백함수
 * @param errorCallback		실패 콜백함수
 ****************************************************************/
bizCommon.prototype.getPopWord = function(range, collection, successCallback, errorCallback){
	range = (range=="" || range == undefined)? "month": range;
	collection = (collection=="" || collection == undefined) ? "auto_nm": collection;
	var param = "target=popword&datatype=json&charset=utf-8";
	param += "&range=" + encodeURIComponent(range);
	param += "&collection=" + encodeURIComponent(collection);
	$.ajax( {
		 type  		 :'GET'
		,async 		 :true
		,url   		 :'/totalsearch/popword.do'
		,data  		 :param
		,dataType    :"json"
		,contentType :"application/x-www-form-urlencoded"
		,success : function(resultData){
			if(typeof successCallback == "function"){
				successCallback(resultData);
			}
		}
		,error : function(xhr, textStatus) {
			if(typeof errorCallback == "function"){
				errorCallback(xhr, textStatus);
			}else{
//				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 보세요 ");
			}
		}
	});
};

/****************************************************************
 * 주소 검색
 * @param scrId		스크린아이디
 * @param param		파라메터
 * @param callback	콜백함수
 ****************************************************************/
bizCommon.prototype.searchZipCode	=	function(scrId, callback){
	window.open("/popup/pop-address.do?srcId=" + scrId + "&callback=" + callback, "popZipcode", "width=660,height=310,scrollbars=1,menubars=0,location=0");
};

/**********************************************************                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      ******
 * 네이버페이 결제예약ID 획득
 * @param
 ****************************************************************/
bizCommon.prototype.getNaverPayReserveId = function(paramBody, successCallback, errorCallback){
//	console.log("****************************************************************");
//	console.log("* bizCommon.getNaverPayReserveId                         start *");
//	console.log("****************************************************************");
	var param = {body : paramBody};
	$.ajax({ type			:	'POST'
			,async			:	true
			,url			:	'/cmcom/naverPayReserveId.do'
			,data			:	JSON.stringify(param)
			,dataType		:	"json"
			,contentType	:	"application/json;charset=UTF-8"
			,success		:	function(resultData){
									if(typeof successCallback == "function"){
										successCallback(resultData);
									}
								}
			,error			:	function(resultData){
									if(typeof errorCallback == "function"){
										errorCallback(resultData);
									}
									else{
									}
								}
	});
};

/****************************************************************
 * EDMS 파일 조회
 * @param arrFileIds		파일ID(Array)
 * @param arrFileNames		파일명(array)
 * @return successCallback	성공콜백
 * @return errorCallback	실패콜백
 ****************************************************************/
bizCommon.prototype.getFileEDMS = function(arrFileIds, arrFileNames, successCallback, errorCallback){
	var param = {
			  arrFileIds : arrFileIds
			, arrFileNames : arrFileNames
	};
	$.ajax({ type			:	'POST'
			,async			:	true
			,url			:	'/cmcom/getEdmsFile.json'
			,data			:	JSON.stringify(param)
			,dataType		:	"json"
			,contentType	:	"application/json;charset=UTF-8"
			,success		:	function(resultData){
//				console.log("EDMS resultData : ", resultData);
									if(typeof successCallback == "function"){
										successCallback(resultData);
									}
								}
			,error			:	function(xhr, textStatus){
									if(typeof errorCallback == "function"){
										errorCallback(xhr, textStatus);
									}
									else{
									}
								}
	});
};

/****************************************************************
 * 원격상담 팝업
 * @param id	노드 아이디
 * @param param		파라메터
 * @param callback	콜백함수
 ****************************************************************/
bizCommon.prototype.remote = function() {
	var url ="";
	var deviceCode = "";
	var ua = window.navigator.userAgent;
	var filter = "win16|win32|win64|mac";
	if ( navigator.platform) {
		if ( filter.indexOf(navigator.platform.toLowerCase()) <0){
			deviceCode = "03"; // 모바일
		} else {
			deviceCode = "01"; // PC
		}
	}
	if ( deviceCode == "01"){
		url = "https://help.hwgi.kr/cm";
	} else {
		if ( (/Android/i).test(ua) ) {
			//url = "https://goo.gl/1BL7JA";
			url = "market://details?id=com.rsupport.rs.activity.rsupport";
		} else if ( (/iPhone/i).test(ua) ){
			url = "https://help.hwgi.kr";
		} else if ( (/iPad/i).test(ua)) {
			url = "https://help.hwgi.kr";
		}else {
			util.alert("준비중입니다.");
			return false;
		}
	}
	 //else if ( (/SMH-M/i).test(ua)) {
	window.open(url, "");
};
/****************************************************************
 * 약관 다운로드 - PC 모바일 구분
 * @param 	value  파일명
 * @param param		파라메터
 * @param callback	콜백함수
 ****************************************************************/
bizCommon.prototype.mobileDown = function(value) {
	var url ="";
	var deviceCode = "";
	var filter = "win16|win32|win64|mac";
	if ( navigator.platform) {
		if ( filter.indexOf(navigator.platform.toLowerCase()) <0){
			deviceCode = "03"; // 모바일
		} else {
			deviceCode = "01"; // PC
		}
	}
	if ( deviceCode == "01"){
			url = "/upload/product/"+value;
			window.open(url, "");
	} else {
		if(confirm('WIFI환경이 아닐 경우, 데이터 요금이 발생할 수 있습니다. 약관을 다운받으시겠습니까?')) {
			url = "/upload/product/"+value;
			window.open(url, "");
		} else {
			return;
		}
	}
};

/****************************************************************
 * 채팅상담 팝업
 * @param id	노드 아이디
 * @param param		파라메터
 * @param callback	콜백함수
 ****************************************************************/
bizCommon.prototype.chat = function(id) {
//	console.log("start");
//	console.log(URL_CHAT_WEBAPPS);
	var nodeId= id;
	var sessionEmail = "";
	var sessionName = "";
	var sessionSsn = "";
	var EE_customerId = "-";
    var EE_customerEmail = sessionEmail;
    var EE_customerName = sessionName;
    var EE_customerTel = "";//sessionMobile;
    var EE_customerNo = sessionSsn;
    var EE_customerSummary = '';
    var domainId= "NODE0000000352"; // 도에인 아이디
    EE_customerSummary = "상담신청";
    var URL_CHAT_WEBAPPS = "https://erms.hwgeneralins.com/enomix"; // 운영계
    var url = URL_CHAT_WEBAPPS+"/Check/?method=forwardSurvey&"
	   +"cmd=survey&domainId="+domainId+"&"
	   +"nodeId="+nodeId+"&cmd=survey&"
	   +"chatType=SVCHI&surveyType=CUSBE";
	openChatWindow(url,'채팅','status = 1,resizable=yes,width=420,height=520',EE_customerId,EE_customerEmail,EE_customerName,EE_customerTel,EE_customerNo,EE_customerSummary);
};
function openChatWindow(theURL,winName,features,customerId,customerEmail,customerName,customerTel,customerNo,customerSummary)
{
	var szCustomInfo = "";
	features = 'status=1,resizable=no,width=510,height=623,scrollbars=auto';
    var addinfo ="&platform=" + escape(encodeURIComponent(navigator.platform))
                        + "&title=" + escape(encodeURIComponent(document.title))
                        + "&url=" + escape(encodeURIComponent(document.URL))
                        + '&referrer=' + escape(encodeURIComponent(document.referrer))
                        + "&app=" + escape(encodeURIComponent(navigator.appName))
                        + szCustomInfo
                        + "&dmy=" + new Date().getTime();
    theURL += addinfo;
    var szCustom = "";
	if (typeof EE_customerId == 'undefined' && typeof customerId != 'undefined'){	szCustom += "&customer_id=" + escape(encodeURIComponent(customerId)); }
    if (typeof EE_customerEmail == 'undefined' && typeof customerEmail != 'undefined'){	szCustom += "&customer_email=" + escape(encodeURIComponent(customerEmail)); }
    if (typeof EE_customerName == 'undefined' && typeof customerName != 'undefined'){	szCustom += "&customer_name=" + escape(encodeURIComponent(customerName)); }
    if (typeof EE_customerTel == 'undefined' && typeof customerTel != 'undefined'){	szCustom += "&customer_tel=" + escape(encodeURIComponent(customerTel)); }
    if (typeof EE_customerNo == 'undefined' && typeof customerNo != 'undefined'){	szCustom += "&customer_no=" + escape(encodeURIComponent(customerNo)); }
    if (typeof EE_customerSummary == 'undefined' && typeof customerSummary != 'undefined'){	szCustom += "&customer_summary=" + escape(encodeURIComponent(customerSummary)); }
    theURL += szCustom;
    window.open(theURL,winName,features);
};
/****************************************************************
 * 판매중단상품 팝업
 * @param
 * @param param		파라메터
 * @param callback	콜백함수
 ****************************************************************/
bizCommon.prototype.openStopProduct = function() {
	$.popup.layer.show('layer_stop');
};

/****************************************************************
 * 공인인증서 로그인/본인인증
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.certLogin = function (callback, flag, bizNo){
	util.checkDelfino.start("certi", function() {
		Delfino.login("login=certLogin", function(result) {
			if (result.status == 1) {
				var
					header = {},
					body = {
						"dvn": "CERT",
						"signedData": result.signData,
						"vidRandom"	: result.vidRandom,
						"flag"		: flag,
						"domain"	: document.domain,
						"bizNo"		: bizNo,
						"scrId"    :  _.last(location.pathname.split("/"))
					};
				bizCommon.registerCustCrtfInfo (body, function (result) {
					callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : ""});
				});
			}
		});
	});
}

/****************************************************************
 * 공인인증서 본인인증 로그인
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.vidCertLogin = function(flag, callback){
	util.checkDelfino.start("vidcerti", function() {
		Delfino.login("login=vidLogin", function(result) {
			if (result.status == 1) {
				var
					header = {},
					body = {
						"dvn": "VID_CERT",
						"signedData": result.signData,
						"vidRandom": result.vidRandom,
						"flag"		: flag,
						"domain"	: document.domain,
						"scrId"    :  _.last(location.pathname.split("/"))
					};
				bizCommon.registerCustCrtfInfo (body, function (result) {
					callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : "", "toGA": result.toGA ? result.toGA : ""});
				});
			}
		});
	});
}
/****************************************************************
 * 공인인증서 본인인증 등록
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.certReg = function(flag, name, callback){
	util.checkDelfino.start("vidcerti", function() {
		Delfino.login("login=vidLogin", function(result) {
			if (result.status == 1) {
				var
					header = {},
					body = {
						"dvn": "REG_CERT",
						"signedData": result.signData,
						"vidRandom": result.vidRandom,
						"flag": flag,
						"ctmNm": name,
						"domain"	: document.domain,
						"scrId"    :  _.last(location.pathname.split("/"))

					};
				bizCommon.registerCustCrtfInfo(body, function (result) {
					callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : ""});
				});
			}
		});
	});
}
/****************************************************************
 * 공인인증서 본인인증 삭제
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.certDel = function(flag, name, callback) {
	util.checkDelfino.start("vidcerti", function() {
		Delfino.login("login=vidLogin", function(result) {
			if (result.status == 1) {
				var
				header = {},
				body = {
					"dvn": "DEL_CERT",
					"signedData": result.signData,
					"vidRandom": result.vidRandom,
					"flag": flag,
					"ctmNm": name,
					"domain"	: document.domain,
					"scrId"    :  _.last(location.pathname.split("/"))

				};
				bizCommon.registerCustCrtfInfo(body, function (result) {
					callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : ""});
				});
			}
		});
	});
}

/****************************************************************
 * 공인인증서 서명 인증(제출용)NEW
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.certSign = function(signObj, callback) {
	util.checkDelfino.start("signcerti", function() {
		Delfino.confirmSign({data: signObj.signDataString, dataType:'strings'}, signObj.confirmFormatString, {cacheCert:true}, function (result) {

			if(result.status == 0){
				sessionStorage.setItem("delfinoCheck","1");
			}

			if (result.status == 1) {
				var
					body = {
						"signedData": result.signData+result.time,
						"vidRandom": result.vidRandom,
						"plno": signObj.plno,
						"flag": signObj.flag,
						"scrId"    :  _.last(location.pathname.split("/"))
					};
				bizCommon.registerCustCrtfSign(body, function (result) {
					callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : "", "fileName": result.fileName});
				});
			}
		});
	});
}

/****************************************************************
 * 공인인증서 서명 인증
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.certOnlySign = function(signObj, callback) {
	util.checkDelfino.start("signcerti", function() {
		Delfino.confirmSign({data: signObj.signDataString, dataType:'strings'}, signObj.confirmFormatString, {cacheCert:true}, function (result) {
			if (result.status == 1) {
				var
					header = {},
					body = {
						"signedData": result.signData,
						"vidRandom": result.vidRandom,
						"plno": signObj.plno,
						"ctmDscno": signObj.ctmDscno,
						"cgafChSeqno": signObj.cgafChSeqno
					};
				bizCommon.registerOnlyCustCrtfSign(header, body, function (result) {
					callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : ""});
				});
			}
		});
	});
}
/****************************************************************
 * 금융인증서 초기화
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.ucpidNonce = '';

bizCommon.prototype.finCertInit = function(){
	if (typeof FinCert !== 'undefined') {

		var sUrl = '/fincert/fin-cert-orginfo.json';
		// 키 정보 호출
		$.ajax(	{type			:	'POST'
				,async			:	true
				,url			:	sUrl
				,data			:	{}
				,dataType		:	"json"
				,contentType	:	"application/json;charset=utf-8"
				,beforeSend : function(xhr){
					if (bizCommon.getLoadStatue()){
						util.loader.start();
					}
				}
				,success		:	function(resultData){
					bizCommon.ucpidNonce = resultData.ucpidNonce;
					// TEST
					// TEST

					FinCert.Sdk.init({
						"orgCode" : resultData.orgId,
						"apiKey"  : resultData.clientId,
						"lang"    : "kor",
						"cssUrls" : ["../../../css/fincert_ui_theme.css"],
						"success" : function(r){
							console.log("금융인증서 초기화 성공");
						},
						"fail"    : function(error){
							console.err("금융인증서 초기화 실패");
						}
					});

				}
				,error			:	function(resultData){
					console.err("금융인증서 초기화 실패");
				}
				,complete		:	function(xhr, textStatus){
					if (bizCommon.getLoadStatue()){
						util.loader.end();
					}
				}
		});
		/*
		FinCert.Sdk.init({
			"orgCode" : (_.isEqual("real", gEnv)? "RF10180001" : "DF10180001"),
			"apiKey"  : (_.isEqual("real", gEnv)? "50f2a8d6-1240-4838-b865-b0bebee49560" : "91b65c91-c2b5-47f9-9e86-5d62539ea8c7"),
			"lang"    : "kor",
			"cssUrls" : ["../../../css/fincert_ui_theme.css"],
			"success" : function(r){
				console.log("금융인증서 초기화 성공");
			},
			"fail"    : function(error){
				console.err("금융인증서 초기화 실패");
			}
		});
		*/
	}
}

/****************************************************************
 * 금융인증서 클라우드 연결해제
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.finCertDisconnect = function(callback, errorCallback){
	FinCert.Sdk.disconnectCloudConn({
		"success" : function(data){
			console.log("자동연결 해제");
			if (callback && typeof callback == 'function') {
				callback(data);
			}
		},
		"fail" : function(error){
			console.log(error.code + " : " + error.message);
			if (callback && typeof callback == 'function') {
				callback(data);
			}
		}
	});
}

/****************************************************************
 * 금융인증서 초기화 호출(전자서명용)
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.finCertSign = function(param, callback, errorCallback){


	var _signInterval = null;
	var _signIntervalCnt = 0;
	var _signIntervalFn = function() {
		if (typeof FinCert !== 'undefined') {
			clearInterval(_signInterval);
			bizCommon.finCertSignStart(param, callback, errorCallback);

		}else{
			if (++_signIntervalCnt >= 10) { // (300 * 10) 3초 대기
				clearInterval(_signInterval);
				alert("죄송합니다. 일시적으로 서비스를 이용할 수 없습니다. 잠시 후 다시 이용해주세요.");
			}
		}
	};

	if(typeof FinCert === 'undefined') {
		_signInterval = setInterval(_signIntervalFn, 1000);
	}else{
		bizCommon.finCertSignStart(param, callback, errorCallback);
	}
}


/****************************************************************
 * 금융인증서 전자서명 등록(전자서명용)
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.finCertSignStart = function(param, callback, errorCallback){

	if (param == null || typeof param != 'object') param = {};
	var signParam = {
			// 전자서명 데이터 포맷 관련 정보들을 설정
			signFormat : {
				type    : 'CMS', //서명 데이터 포맷 'CMS' : RFC 2630, 'PKCS1', Default : 'CMS
				CMSInfo : { // 서명 데이터 포맷(type)를 'CMS'로 설정한 경우에만 셋팅
					/*
					 * 주민(사업자)등록번호
					 * 주민번호 수집이 가능하지 않은 경우를 대비하여 dummy 값을 넘겨도 VID 정보를 포함한 전자서명을 수행함
					 * Default : VID 정보를 포함하지 않음
					 */
					ssn : "dummy",
					/*
					 * 서명 시각
					 * 'YYYYMMDDHHmmSS' : UTC Time ex)20210114070000
					 * 'CLIENT' : JS에서 생성한 클라이언트 기준시간
					 * 'CLOUD_SERVER' : 클라우드에서 인증서를내려주는 서버 기준 시간 (UTC)
					 * Default : 생성하지 않음
					 */
					time : 'CLOUD_SERVER',
					/*
					 * 서명 데이터(CMS Data)생성 시 원문이 포함되지않는지 여부
					 * 서명 데이터를 자체 검증하지 않고 외부에 검증을 위탁 시, 민감한 정보 등이 포함되어 있는 원문을 외부에 제공하지 않고, 서명 데이터만 외부에 검증 위탁하고자 할 때 사용할 수 있음
					 * 인증서비스 표준방식의 "원문없는 전자서명 검증 기능 사용"시 필요
					 * RFC 2630 참고(SignedData.encapContentInfo.eContent를 포함하지 않음)
					 * content로 'hash'를 사용하는 경우 반드시 'true'여야 함
					 * Default : false
					 */
					// withoutContent : false,
					/*
					 * ContentInfo 형식의 CMS Signed Data 생성 여부(RFC 2630의 3. GeneralSyntax, 5.Signed-data Content Type 참고)
					 * true : ContentInfo 형식으로 감싼 SignedData
					 * false : SignedData
					 * Default : true
					 */
					// generalSyntax : true,
					/*
					 * VID 검증을 위한 R값 추출 여부 (결과값의 rValue 참고)
					 * (SignedData 내 VID 정보 포함 여부와무관)
					 * Default : false
					 */
					includeR : true
				}
			},

			/*
			 * 전자서명 원문 관련 정보들을 설정
			 * plainText와 binary, hash 중 하나를 필수로 셋팅해야 함(둘이상 셋팅 시 오류 처리)
			 * 재전송 방지를 위한 nonce를 포함할 것을 권고
			 * 상세 내용은 '재전송공격 방지정보(Nonce) 생성 및 검증' 참고
			 */
			content : {
				// 평문 형식의 전자서명 원문 관련 정보 설정(CMS포맷 허용)
				plainText : {
					plainTexts : [param], // 전자서명을 수행할 원문으로, 다중 전자서명의 경우에는 각 전자서명의 원문 JSON을 Array에 포함시켜 파라미터로 전달
					encoding   : "UTF-8"  // 서명 인코딩 : 'UTF-8', 'EUC-KR', Default : 'EUC-KR'
				}
			},

			/*
			 * 서명 알고리즘
			 * 'RSASSA-PKCS1-v1_5_SHA256' : RSASSA-PKCS1-v1_5 + SHA256
			 * 'RSASSA-PSS_SHA256_MGF_SHA256' : RSASSA-PSS + SHA256 + MGF1_SHA256 (saltLength는 32, trailerField는 default)
			 * Default : 'RSASSA-PKCS1-v1_5_SHA256'
			 */
			algorithms : 'RSASSA-PKCS1-v1_5_SHA256',

			// 전자서명 표시 관련 옵션들을 정의
			view : {
				/*
				 * 인증서 선택 창 표시 OID(현재는 OID가 1종류이므로, 추후 다른 OID 추가시 기능 구현 예정)
				 * OID별로 true / false를 명시
				 * { '1.2.410.200005.1.1.1.10': true } (금융인증서 OID : '1.2.410.200005.1.1.1.10')
				 * Default : 인증서 선택 창에 표시될 정책(종류)에 제한 없음
				 */
				// oid : { '1.2.410.200005.1.1.1.10': true },

				/*
				 * 서명 내용 표시 여부(서명 데이터 포맷이 'CMS'인 경우에만)
				 * Default : false
				 */
				enableTextView : false,
				lastAccessCert : false
			},

			// 전자서명 관련 부가정보들을 설정
			info : {
				/*
				 * 사용자 전자서명 거래 종류(전자서명 목적과 가장 부합하는 종류로 셋팅할 것)
				 * '01' : 로그인, 회원관리
				 * '02' : 송금 (이체, 자동송금관리 등)
				 * '03' : 금융상품가입/해지 (예적금, 대출, 보험, 펀드등)
				 * '04' : 전자계약체결/해지 (근로, 공급, 용역, 거래, 각종 동의서 등)
				 * '05' : 납부/결제 (자동납부관리, 공과금 납부, 카드대금 결제 등)
				 * '06' : 증명서발급
				 * '07' : 자산연동 (오픈뱅킹, 마이데이터 등)
				 * '08' : 인증수단관리 (인증서, 보안매체 폐지 등), 보안설정 (비밀번호 변경 등)
				 * '11' : 로그인 (증권)
				 * '99' : 기타
				 */
				signType : param["sType"]

			},

			success : function(data) {
				console.log("전자서명 성공 : " + JSON.stringify(data, null, 4));
				if (callback && typeof callback == 'function') {
					callback(data);
				}
			},
			fail : function(error) {
				console.log("전자서명 실패 : " +error);
				if (errorCallback && typeof errorCallback == 'function') {
					error.type = "sign";
					errorCallback(error);
				}
			}
	};

	FinCert.Sdk.sign(signParam);
}

/****************************************************************
 * 금융인증서 초기화 호출(본인인증용)
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.finCertAuth = function(param, callback, errorCallback){
	//debugger;

	var _signInterval = null;
	var _signIntervalCnt = 0;
	var _signIntervalFn = function() {
		if (typeof FinCert !== 'undefined') {
			clearInterval(_signInterval);
			bizCommon.finCertAuthStart(param, callback, errorCallback);

		}else{
			if (++_signIntervalCnt >= 10) { // (300 * 10) 3초 대기
				clearInterval(_signInterval);
				alert("죄송합니다. 일시적으로 서비스를 이용할 수 없습니다. 잠시 후 다시 이용해주세요.");
				// TEST
				// TEST
			}
		}
	};

	if(typeof FinCert === 'undefined') {
		_signInterval = setInterval(_signIntervalFn, 1000);
	}else{
		bizCommon.finCertAuthStart(param, callback, errorCallback);
	}
}

/****************************************************************
 * 금융인증서 본인인증 등록(본인인증용)
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.finCertAuthStart = function(param, callback, errorCallback) {
	//debugger;
	var ispUrl = 'www.hwgeneralins.com';
	if(!_.isEqual("real", gEnv)) {
		ispUrl = 'www.hwgitest.com';
	}

	if (param == null || typeof param != 'object') param = {};
	var signParam = {
			// 전자서명 데이터 포맷 관련 정보들을 설정
			signFormat : {
				type    : 'CMS',
				CMSInfo : {
					ssn : "dummy",
					time : 'CLOUD_SERVER',
					includeR : true
				}
			},
			content : {
				ucpidInfo : {
				    ispUrlInfo: ispUrl,
				    ucpidNonce: bizCommon.ucpidNonce,
				    userAgreeInfo: {
				        realName: true,
				        gender: true,
				        birthDate : true,
				        ci: true
				    },
				    userAgreement: '사단법인 금융결제원이 제공하는 금융인증서 본인확인서비스를 이용하여 수집한 개인정보를 한화손보 전자금융거래 회원가입 자격 확인, 보험계약관계 여부 확인 업무에서 이용 및 활용하는 것에 동의합니다.'
				}
			},
			algorithms : 'RSASSA-PKCS1-v1_5_SHA256',
			view : {
				enableTextView : false,
				lastAccessCert : false
			},
			info : {
				/*
				 * 사용자 전자서명 거래 종류(전자서명 목적과 가장 부합하는 종류로 셋팅할 것)
				 * '01' : 로그인, 회원관리
				 * '02' : 송금 (이체, 자동송금관리 등)
				 * '03' : 금융상품가입/해지 (예적금, 대출, 보험, 펀드등)
				 * '04' : 전자계약체결/해지 (근로, 공급, 용역, 거래, 각종 동의서 등)
				 * '05' : 납부/결제 (자동납부관리, 공과금 납부, 카드대금 결제 등)
				 * '06' : 증명서발급
				 * '07' : 자산연동 (오픈뱅킹, 마이데이터 등)
				 * '08' : 인증수단관리 (인증서, 보안매체 폐지 등), 보안설정 (비밀번호 변경 등)
				 * '11' : 로그인 (증권)
				 * '99' : 기타
				 */
				signType : param["sType"]
			},
			success : function(data) {
				console.log("전자서명 성공 : " + JSON.stringify(data, null, 4));
				FinCert.Sdk.getCertInfoList({
					success : function(data2) {
						var selCertSeqNum = data.certSeqNum;
						data2.certInfos.forEach(certInfo => {
							if(certInfo.certSeqNum === selCertSeqNum) {
								data.certSubjectDn = certInfo.certSubjectDn;
								data.notAfterDtm = certInfo.notAfterDtm.replace('T', ' ').replace('Z', '');
								data.regOrgName = certInfo.regOrgName;
								data.certTypeName = certInfo.certTypeName;
							}
						});
						if (callback && typeof callback == 'function') {
							callback(data);
						}
					},
					fail : function(error) {
						console.log("전자서명 실패 : " +error);
						if (errorCallback && typeof errorCallback == 'function') {
							error.type = "sign";
							errorCallback(error);
						}
					}
				});
			},
			fail : function(error) {
				console.log("전자서명 실패 : " +error);
				if (errorCallback && typeof errorCallback == 'function') {
					error.type = "sign";
					errorCallback(error);
				}
			}
	};
	FinCert.Sdk.sign(signParam);
}
/****************************************************************
 * 금융인증서 등록 / 삭제
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.finCertRegDel = function(result, callback ) {
	var notAfterDate = result.notAfterDtm.replace(/-/gi, '').replace("T"," ");
	var body = {
			"certSubjectDn": result.certSubjectDn,
			"certSeqNum"  : result.certSeqNum,
			"notAfterDtm" : notAfterDate,
			"flag"		  : "02",
			"ctmNm"       : $("#name").val(),
			"domain"	  : document.domain,
			"scrId"    	  :  _.last(location.pathname.split("/"))
	};
	if(_.isEqual(result.nFilterGB, "1")){
		body["dvn"] = "REG_FINCERT";
	}else{
		body["dvn"] = "DEL_FINCERT";
	}
	bizCommon.registerCustCrtfInfo(body, function (result) {
		callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : ""});
	});
}



/****************************************************************
 * 금융인증서 본인인증 로그인
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.vidFinCertLogin = function(result, callback){
	var notAfterDate = result.notAfterDtm.replace(/-/gi, '').replace("T"," ");
	var body = {
				"dvn"		   	: "VID_FINCERT",
				"certSubjectDn"	: result.certSubjectDn,
				"certSeqNum"  	: result.certSeqNum,
				"flag"			: result.flag,
				"domain"		: document.domain,
				"scrId"    	    :  _.last(location.pathname.split("/"))
		};
	bizCommon.registerCustCrtfInfo (body, function (result) {
		callback({"rCode": result.rCode, "rMsg": result.rMsg ? result.rMsg : "", "toGA": result.toGA ? result.toGA : ""});
	});
}

/****************************************************************
 * 에러 로그
 * @param ssn , name ,contractNo ,insuName ,errorStatus ,errorMsg,siteGb ,bunnabGb ,amount,startPoint,endPoint
 ****************************************************************/
bizCommon.prototype.errorLog = function(params){
	$.ajax({
		method: "POST",
		url: "/cmcom/error.json",
		data: params,
		dataType: "json"
	}).done(function(data) {
		if(data.rtn  == "1"){
			return true;
		}else{
			return false;
		}
	}).fail(function(jqXHR, textStatus) {
		alert("xhr : " + jqXHR + ", textStatus : " + textStatus);
		return false;
	});
}

/****************************************************************
 * Json 데이터를 호출해서 결과를 CallBack 에 돌려줌
 * @param screenId
 * @param txCode
 * @param fnCd
 * @param nextCt
 * @param nextPagefind
 * @param callBack
 * @param paramHeader
 * @param paramBody
 * @param errorCallback
 ****************************************************************/
bizCommon.prototype.ajaxJson = function(jsonURL, paramBody, callBack, errorCallback, asyncFlag) {
	if(asyncFlag == null){
		asyncFlag = true;
	}

	/* XSS 체크*/
	if(!util.xss.chkParam(paramBody)){return false;};

	$.ajax( {
		 type :'POST'
		,async:asyncFlag
		,url : jsonURL
		,data: JSON.stringify(paramBody)
		,dataType :"json"
		,contentType :"application/json;charset=UTF-8"
		,beforeSend : function(xhr){
			if (bizCommon.getLoadStatue()){
				util.loader.start();
			}
		}
		,success : function(resultData){
			if(resultData==""){
				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function() {
					if(!!errorCallback && typeof errorCallback == "function") {
						errorCallback();
					}
				});
			} else {
				if(typeof callBack == "function") {
					callBack(resultData);
				}
			}
		}
		,error : function(xhr, textStatus) {
			if (xhr.status === 901) {
				location.href = "/util/login/login.do";
			} else {
				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function() {
					if(!!errorCallback && typeof errorCallback == "function") {
						errorCallback();
					}
				});
			}
		}
		,complete : function(xhr, textStatus) {
			if (bizCommon.getLoadStatue()) {
				util.loader.end();
			}
		}
	});
};

bizCommon.prototype.ajaxJsonFrm = function(jsonURL, paramBody, callBack, errorCallback, asyncFlag) {
	if(asyncFlag == null){
		asyncFlag = true;
	}

	/* XSS 체크*/
	if(!util.xss.chkParam(paramBody)){return false;};

	$.ajax( {
		 type :'POST'
		,async:asyncFlag
		,url : jsonURL
		,data: paramBody
		,dataType :"json"
//		,contentType :"application/json;charset=UTF-8"
		,beforeSend : function(xhr){
			if (bizCommon.getLoadStatue()){
				util.loader.start();
			}
		}
		,success : function(resultData){
			if(resultData==""){
				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function() {
					if(!!errorCallback && typeof errorCallback == "function") {
						errorCallback();
					}
				});
			} else {
				if(typeof callBack == "function") {
					callBack(resultData);
				}
			}
		}
		,error : function(xhr, textStatus) {
			if (xhr.status === 901) {
				location.href = "/util/login/login.do";
			} else {
				util.alert("데이터 전송이 지연되고 있습니다. 잠시 후 다시 시도해 주세요 ", function() {
					if(!!errorCallback && typeof errorCallback == "function") {
						errorCallback();
					}
				});
			}
		}
		,complete : function(xhr, textStatus) {
			if (bizCommon.getLoadStatue()) {
				util.loader.end();
			}
		}
	});
};

/****************************************************************
 * 금융인증서 전자서명 .der (금감원제출용)
 * @param callback 	콜백
 ****************************************************************/
bizCommon.prototype.registerFinCertCustCrtfInfo = function(paramBody, callBack, errorCallBack) {
	// XSS 체크
	if(!util.xss.chkParam(paramBody)) return false;
	// Json 전송을 위해서 스트일 형태로 변환
	var inputData	=	JSON.stringify(paramBody);
	// 인증서비스 호출
	$.ajax(	{type			:	'POST'
			,async			:	true
			,url			:	'/cmcom/finSign-service.json'
			,data			:	inputData
			,dataType		:	"json"
			,contentType	:	"application/json;charset=utf-8"
			,success		:	function(resultData){
									if(typeof callBack == "function"){
										callBack(resultData);
									}
								}
			,error			:	function(resultData){
									if(resultData == null){
										util.alert("본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.");
									}
									else{
										if(typeof errorCallBack == "function"){
											resultData.rMsg	=	"본인 인증 정보 등록 과정에서 오류가 발생했습니다. 잠시후에 다시 해주시고 그래도 문제가 지속되면 고객상담센터(1566-8000)로 문의하여 주시기 바랍니다.";
											errorCallBack(resultData);
										}
									}
								}
			,complete		:	function(xhr, textStatus){
									if (bizCommon.getLoadStatue()){
										util.loader.end();
									}
								}
	});

}

/****************************************************************
 * 이용통계 hw_pg.js : Apply
 * @param pflag
 * @param pPageNm
 ****************************************************************/
bizCommon.prototype.smtHwpgApply = function(pflag, pPageNm){
	var params = {
		ctgrMenuFlgcd : pflag,
		menuNm : pPageNm
	}

	$.ajax({
		method: "POST",
		url: "/cmcom/smt-hwpg-apply-upd.json",
		data: JSON.stringify(params),
		dataType: "json",
		contentType :"application/json;charset=UTF-8"
	}).done(function(data) {
		if(data.resultCd  == "00"){
			return true; //등록성공
		}else{
			return false; //등록실패
		}
	}).fail(function(jqXHR, textStatus) {
		console.log("xhr : " + jqXHR + ", textStatus : " + textStatus);
		return false;
	});
}

/****************************************************************
 * 고객서비스이용로그 저장(해지방어)
 * @param params
 ****************************************************************/
bizCommon.prototype.insertWbCtmSrvUsLog = function(params){
	$.ajax({
		method: "POST",
		url: "/cmcom/insert-wbctmsrvuslog.json",
		data: JSON.stringify(params),
		dataType: "json",
		contentType :"application/json;charset=UTF-8"
	}).done(function(data) {
		if(data.resultCd  == "00"){
			return true; //등록성공
		}else{
			return false; //등록실패
		}
	}).fail(function(jqXHR, textStatus) {
		console.log("xhr : " + jqXHR + ", textStatus : " + textStatus);
		return false;
	});
}


/****************************************************************
 * 이벤트 클릭 이벤트 이용 통계 쌓기
 * @param params
 ****************************************************************/
bizCommon.prototype.evnentStatiscs = function(cmpgRgtId, cmpgRgtSeqno, cmpgCtmBhvrTpcd, cmpgScrButtSeqno, clickElement, eventNo){

	var currentEvent = window.event || event;
	var currentAnchor = clickElement ? clickElement : null;

	var originalUrl = currentAnchor ? currentAnchor.getAttribute('href') : '';
	var targetAttr = currentAnchor? currentAnchor.getAttribute('target') : '';

	if(originalUrl && originalUrl !== "#" && !originalUrl.startsWith('javascript:')){
		if(currentEvent){
			currentEvent.preventDefault();
		}
	}

	if(cmpgRgtId != null && cmpgRgtSeqno != null){
		var paramBody = {
		        			"eventNo" : eventNo,
		        			"cmpgRgtId" : cmpgRgtId,
		        			"cmpgRgtSeqno" : cmpgRgtSeqno,
		        			"cmpgCtmBhvrTpcd" : cmpgCtmBhvrTpcd,
		        			"cmpgScrButtSeqno" : cmpgScrButtSeqno
		        	};
		$.ajax({
		       		 type :'POST'
		       		,url : "/globalStatiscs/event-statics.json"
		       		,data: JSON.stringify(paramBody)
		       		,dataType :"json"
		       		,contentType :"application/json;charset=UTF-8"
					, async : true
					,success : function(resultData){

			   			setTimeout(function(){
			   				navigateWithMarking(originalUrl,targetAttr,false,"event");
			   			},150);
			   		}
			   		,error : function(xhr, textStatus) {

			   			setTimeout(function(){
			   				navigateWithMarking(originalUrl,targetAttr, true,"");
			   			},150);
			   		}
		       	});
	}else{
		if(originalUrl && originalUrl !== '#' && !originalUrl.startsWith('javascript:')){
			navigateWithMarking(originalUrl,targetAttr, true,"");
		}
	}

}
/****************************************************************
 * 배너 클릭 이벤트 이용 통계 쌓기
 * @param params
 ****************************************************************/
bizCommon.prototype.bannerStatiscs = function(bannGpId, bannSeqno, cmpgRgtId, cmpgRgtSeqno, cmpgCtmBhvrTpcd,cpltScrUrlNm){

	if(cmpgRgtId != "" && cmpgRgtSeqno != ""){
		var paramBody = {
	        			"bannGpId" : bannGpId,
	        			"bannSeqno" : bannSeqno,
	        			"cmpgRgtId" : cmpgRgtId,
	        			"cmpgRgtSeqno" : cmpgRgtSeqno,
	        			"cpltScrUrlNm" : cpltScrUrlNm,
	        			"cmpgCtmBhvrTpcd" : "03"
	        	};

		$.ajax({
	       		 type :'POST'
	       		,url : "/globalStatiscs/banner-statics.json"
	       		,data: JSON.stringify(paramBody)
	       		,dataType :"json"
				,async:false
	       		,contentType :"application/json;charset=UTF-8"
	       	});
	}
}

/****************************************************************
 * index.jps 배너 클릭 이벤트 이용 통계 쌓기
 * @param params
 ****************************************************************/
bizCommon.prototype.gaEventOpen2 =  function(ntcwrSeqno, v, w, t, bannGpId, bannSeqno, cmpgRgtId, cmpgRgtSeqno, cpltScrUrlNm) {

	btnGaEvent("대표홈페이지_PC_공통_메인",v,w);

	//클릭 이벤트 객체와 실제 <a> 태그 정보 추출
	var currentEvent = window.event || event;
	var currentAnchor = currentEvent ? (currentEvent.currentTarget  || currentEvent.target.closet('a')) : null;

	//사용자가 임의로 작성해둔 HTML 속성을 실행 시점에서 추출
	var originalUrl = ntcwrSeqno;
	var targetAttr = t;

	// 즉시이동 stop
	if(currentEvent && typeof currentEvent.preventDefault === 'function'){
		currentEvent.preventDefault();
	}

	if(!originalUrl || originalUrl === '#'){
		return;
	}

	if(cmpgRgtId != "" && cmpgRgtSeqno != ""){
		var paramBody = {
    			"bannGpId" : bannGpId,
    			"bannSeqno" : bannSeqno,
    			"cmpgRgtId" : cmpgRgtId,
    			"cmpgRgtSeqno" : cmpgRgtSeqno,
    			"cpltScrUrlNm" : cpltScrUrlNm,
    			"cmpgCtmBhvrTpcd" : "03"
    	};


		$.ajax({
	   		 type :'POST'
	   		,url : "/globalStatiscs/banner-statics.json"
	   		,data: JSON.stringify(paramBody)
	   		,dataType :"json"
	   		,async:true
	   		,contentType :"application/json;charset=UTF-8"
	   		,success : function(resultData){

	   			setTimeout(function(){
	   				navigateWithMarking(originalUrl,targetAttr,false,"banner");
	   			},150);
	   		}
	   		,error : function(xhr, textStatus) {

	   			setTimeout(function(){
	   				navigateWithMarking(originalUrl,targetAttr, true,"");
	   			},150);
	   		}
	   	});

	}else{
		if(originalUrl && originalUrl !== '#' && !originalUrl.startsWith('javascript:')){
			navigateWithMarking(originalUrl,targetAttr, true,"");
		}
	}
}


function navigateWithMarking(url,target, isError, tag){
	if(!url || url === '#' || url.startsWith('javascript:')){
		return;
	}

	var isExternal = url.startsWith('http') && !url.includes(location.hostname);
	if(isError || isExternal){
		if(target === '_blank'){
			window.open(url, '_blank');
		}else{
			location.href = url
		}
		return ;
	}


	var separator = url.includes('?') ? '&' : '?';
	var markedUrl = "";
	var hasBannerInURl = location.search.includes("isBanner=Y");

	if(tag === "banner"){
		markedUrl = url + separator + 'isBanner=Y';
	}else if(tag === "event"){

		if(hasBannerInURl){
			// 배너 > 이벤트 상세 > 이벤트 버튼 클릭 > 서비스 완료 일때에는 배너 완료로 쌓아야 한다.
			markedUrl = url + separator + 'isBanner=Y';
		}else{
			markedUrl = url + separator + 'isEvent=Y';
		}
	}

	if(target === '_blank'){
		window.open(markedUrl, '_blank');
	} else{
		location.href = markedUrl;
	}
}

/****************************************************************
 * 통계 세션파기
 * @param params
 ****************************************************************/
bizCommon.prototype.deleteSession = function(){

	$.ajax({
	       		 type :'POST'
	       		,url : "/globalStatiscs/delete-session.json"
	       		,dataType :"json"
				,async:false
	       		,contentType :"application/json;charset=UTF-8"
	       	});
}

var bizCommon = new bizCommon();	//공통 객체 클래스 생성