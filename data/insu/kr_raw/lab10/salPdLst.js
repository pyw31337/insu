/*
 * COPYRIGHT (c) MERITZ Fire Insurance 2015
 * This software is the proprietary information of MERITZ Fire Insurance.
 * 
 * Modeler : 김동후
 *
 * Revision History
 * Author Date       Description
 * ------ ---------- -----------
 * 김동후 2015-08-24 First Draft
 */
(function(angular, mz) {

	// 모듈 초기화
	var cfg = mz.lib.bundle(['']);
	var bc = {
			retrievePdList: 'f.cg.he.cu.ua.o.bc.PbanBc.retrievePdList',
			retrieveSalPdList: 'f.cg.he.cu.ua.o.bc.PbanBc.retrieveSalPdList',
			retrieveSalPdListForCdNm: 'f.cg.he.cu.ua.o.bc.PbanBc.retrieveSalPdListForCdNm',
			retrieveSalPdSchList: 'f.cg.he.cu.ua.o.bc.PbanBc.retrieveSalPdSchList',
				
	};
	mz.init(cfg, bc);
	

	// 모듈 설정
	mz.config([{
		path: '/',
		name: 'salPdLst',
		tpl: 'biz/cu/ua/pdpban/salPdLst'
	}, {
		path: '/01',
		name: 'salPdSchLst',
		tpl: 'biz/cu/ua/pdpban/salPdSchLst'
	}, {
		path: '/02',
		name: 'salSuspPdLst',
		tpl: 'biz/cu/ua/pdpban/salSuspPdLst'
	}, {
		path: '/03',
		name: 'salSuspPdSchLst',
		tpl: 'biz/cu/ua/pdpban/salSuspPdSchLst'
	}], '/');

	/**
	 * @method salPdLstController
	 * @param {o} co - 상품목록/판매상품목록 
	 * @param {o}  - 스코프
	 */
	mz.controller('salPdLst', function(co, $scope) {
		var log = co.get('logger').getLogger('salPdLst');
		var bc = co.get('bc');
		var location = co.get('location');
		var util = co.get('util');
		var fileUtil = co.get('fileUtil');
		var $timeout = co.get('$timeout');
		var sessionParam = location.getSessionParam() || {};
		
		
		log.out("salPdLst page loading!!!");

		/* - init --------------------------------- */

		init();

		/* - public ------------------------------- */
		/**
		 * @method 판매 중지 상품 목록 페이지 이동
		 */
		$scope.selIndex = 0;
		$scope.goSuspPdLst = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/02");
			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_01").focus();
			},500);

		};
		
		$scope.pdfDown = function(item,fileCnt,ttlNm){
			var orgFileNm = "";
			if(fileCnt == "file1"){
				orgFileNm = ttlNm + "약관.pdf";
			}else if(fileCnt == "file2"){
				orgFileNm = ttlNm + "사업방법서.pdf";
			}else if(fileCnt == "file3"){
				orgFileNm = ttlNm + "요약서.pdf";
			}else if(fileCnt == "file4"){
				orgFileNm = ttlNm + "상품설명서.pdf";
			}
//			orgFileNm= util.replaceAll(orgFileNm,'(', '%28');
//			orgFileNm= util.replaceAll(orgFileNm,')', '%29');
//			orgFileNm= util.replaceAll(orgFileNm,',', ' ');
			log.out("fileCnt",fileCnt);
			log.out("getCrytoData ",util.getCrytoData(item, fileCnt));
			var param = {
			    path: util.getCrytoData(item, fileCnt), //path의 정확한 용도는 모름
			    id: util.getCrytoData(item, fileCnt), //반드시 경로+파일명
			    orgFileName: orgFileNm
			   };
			log.out("param", param);
			   fileUtil.download('/hp/fileDownload.do', param);

		};
		
		$scope.selectPd = function(idx){
			$scope.selIndex = idx;
			$scope.selDtlIndex = null;	
			retrievePdList1(idx +1);
			
		};
		
		$scope.selectDtlPd = function(idx, nwPdCd){
			$scope.selDtlIndex = idx;
			retrieveSalPdListForCdNm(nwPdCd);
		};
		
		$scope.goSch = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/01");
		};
		
		/* - private ------------------------------ */
		/**
		 * @method retrievePbanLst - 보험금융상품등록부 목록 조회 (최초 init시에만 호출됨)
		 */
		function retrievePdList(srtSq) {
			var param = { 
					notfYn : "Y",
					srtSq : srtSq
			};
			bc.retrievePdList(param).then(function(result) {
				log.out(result);
				//prcesResultDivCd 0 이면성공, 1 이면실패
				if(result.header && result.header.prcesResultDivCd == '0'){
					$scope.pdList = result.body.pdList;
					$scope.pdDtlList = result.body.pdDtlList;
					$scope.selectedList = [];
					angular.forEach($scope.pdDtlList, function(info,key) {
						if(info.srtSq == srtSq){
							$scope.selectedList.push(info);
						}
		            });

					/**
					 * sessionParam의 selDtlTtlNm 존재시, 해당 보험상품명 디폴트 선택
					 * (ex) [자동차/운전자/화재 > 대리운전자동차 특약 > 상품설명서 및 약관] 진입시, [자동차보험 > 자동차취급업자종합보험] 선택
					 */
					var showAllSalPdList = true;
					if (sessionParam && sessionParam.selDtlTtlNm && sessionParam.selDtlTtlNm != '') {
						var data = findDtlInfo($scope.selectedList, sessionParam.selDtlTtlNm);
						if (data.index > -1) {
							showAllSalPdList = false;
							$scope.selectDtlPd(data.index, data.dtlInfo.nwPdCd);
						}
					}
					if (showAllSalPdList) {
						retrieveSalPdList($scope.selectedList[0]== undefined ? '' : $scope.selectedList[0].cmCommCd);
						angular.copy($scope.pdDtlList,$scope.selectedList);

						//보험상품명 textarea 스크롤 문제
						setTimeout(function(){
							styleFormMethod();
						},10);
					} else {
						angular.copy($scope.pdDtlList,$scope.selectedList);
					}
				} else {					
					//실패시 에러메시지 처리
					alert(result.msg.standMsg);
					return false;
				}
			});
		}

		/**
		 * ttlNm에 해당하는 보험상품정보 반환 (nwPdCd는 개발/운영계 상이)
		 */
		function findDtlInfo(list, ttlNm) {
			var data = { 
				index: -1,
				dtlInfo: {}
			};
			for (var i=0; i<list.length; i++) {
				if (list[i].ttlNm == ttlNm) {
					data.index = i;				// 보험상품 순번
					data.dtlInfo = list[i];		// 보험상품 정보
					break;
				}
			}
			return data;
		}
		
		function retrievePdList1(srtSq) {
			var param = { 
					notfYn : "Y",
					srtSq : srtSq
			};
			bc.retrievePdList(param).then(function(result) {
				log.out(result);
				//prcesResultDivCd 0 이면성공, 1 이면실패
				if(result.header && result.header.prcesResultDivCd == '0'){
					//$scope.pdList = result.body.pdList;
					$scope.pdDtlList = result.body.pdDtlList;
					$scope.selectedList = [];
					angular.forEach($scope.pdDtlList, function(info,key) {
						if(info.srtSq == srtSq){
							$scope.selectedList.push(info);
						}
		            });
					
					retrieveSalPdList($scope.selectedList[0]== undefined ? '' : $scope.selectedList[0].cmCommCd);
					angular.copy($scope.pdDtlList,$scope.selectedList);
					
					// ttlNm 으로 구분하고 향후에 코드등을 구분, 리스트에서 제외
					$scope.selectedList = $scope.selectedList.filter(function(item) {
						if ( item.ttlNm == "주택∙온실 풍수해보험(Ⅰ)" ||  
								item.ttlNm == "단체가입 주택 풍수해보험(Ⅱ)" ||
								item.ttlNm == "실손∙비례보상 주택 풍수해보험(Ⅲ)" ||
								item.ttlNm == "실손보상 소상공인 풍수해보험(Ⅵ)" ) {
							// 리스트에 넣지 않는다.
						} else {
							return item;
						}
					});
					
					//보험상품명 textarea 스크롤 문제
					setTimeout(function(){
						styleFormMethod();
					},10);
					
				} else {					
					//실패시 에러메시지 처리
					alert(result.msg.standMsg);
					return false;
				}
			});
		}
		
		/**
		 * @method retrievePbanLst -판매상품 상품종류별 전체 다운로드 목록 조회
		 */
		function retrieveSalPdList(cmPdDivCd) {
			var param = { 
					cmPdDivCd : cmPdDivCd,
					notfYn : "Y",
					bcType : 'SALPD_LST'
			};
			bc.retrieveSalPdList(param).then(function(result) {
				$scope.salPdLst = result.body.salPdList;
				
			});
		}
		
		/**
		 * @method retrievePbanLst -판매상품 상품명별 다운로드 목록 조회
		 */
		function retrieveSalPdListForCdNm(nwPdCd) {
			var param = { 
					notfYn : "Y",
					nwPdCd : nwPdCd
			};
			
			bc.retrieveSalPdListForCdNm(param).then(function(result) {
				$scope.salPdLst = result.body.salPdList;
				
			});
		}
		/**
		 * @method init - 초기화
		 */
		function init() { 
			retrievePdList('1');
		}
		
	});
	
	/**
	 * @method salPdSchLstController
	 * @param {o} co - 상품목록/판매상품목록 
	 * @param {o}  - 스코프
	 */
	mz.controller('salPdSchLst', function(co, $scope) {
		var log = co.get('logger').getLogger('salPdSchLst');
		var bc = co.get('bc');
		var location = co.get('location');
		var util = co.get('util');
		var fileUtil = co.get('fileUtil');
		var $timeout = co.get('$timeout');
		
		
		log.out("salPdSchLst page loading!!!");

		/* - init --------------------------------- */

		init();
		$scope.searchKeyword = "";
		$scope.searchErr = false;
		$scope.showSalPdList = false;

		/* - public ------------------------------- */
		/**
		 * @method 판매 중지 상품 목록 페이지 이동
		 */
		$scope.selIndex = 0;
		$scope.goSalPdLst = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/");
		};
		$scope.goSuspPdLst = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/02");
			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_01").focus();
			},500);
		};
		
		$scope.pdfDown = function(item,fileCnt,ttlNm){
			var orgFileNm = "";
			if(fileCnt == "file1"){
				orgFileNm = ttlNm + "약관.pdf";
			}else if(fileCnt == "file2"){
				orgFileNm = ttlNm + "사업방법서.pdf";
			}else if(fileCnt == "file3"){
				orgFileNm = ttlNm + "요약서.pdf";
			}else if(fileCnt == "file4"){
				orgFileNm = ttlNm + "상품설명서.pdf";
			}
//			orgFileNm= util.replaceAll(orgFileNm,'(', '%28');
//			orgFileNm= util.replaceAll(orgFileNm,')', '%29');
//			orgFileNm= util.replaceAll(orgFileNm,',', ' ');
			log.out("fileCnt",fileCnt);
			log.out("getCrytoData ",util.getCrytoData(item, fileCnt));
			var param = {
			    path: util.getCrytoData(item, fileCnt), //path의 정확한 용도는 모름
			    id: util.getCrytoData(item, fileCnt), //반드시 경로+파일명
			    orgFileName: orgFileNm
			   };
			log.out("param", param);
			   fileUtil.download('/hp/fileDownload.do', param);

		};
		
		$scope.goSch = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/");
			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_02").focus();
			},500);
		};
		
		$scope.titleSearch = function() {
			$scope.showSalPdList = true;
			retrieveSalPdSchList();
		};
		
		/* - private ------------------------------ */
		/**
		 * @method retrievePbanLst -판매상품 상품명별 다운로드 목록 조회
		 */
		function retrieveSalPdSchList() {
			var param = { 
					notfYn : "Y",
					keyWord: $scope.searchKeyword
			};
			bc.retrieveSalPdSchList(param).then(function(result) {
				$scope.salPdLst = result.body.salPdList;
			});
		}
		/**
		 * @method init - 초기화
		 */
		function init() {

			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_02").focus();
			},500);
		}
		
	});

	/**
	 * @method salSuspPdLstController
	 * @param {o} co - 상품목록/판매중지상품목록
	 * @param {o}  - 스코프
	 */
	mz.controller('salSuspPdLst', function(co, $scope) {
		var log = co.get('logger').getLogger('salPdLst');
		var bc = co.get('bc');
		var location = co.get('location');
		var util = co.get('util');
		var fileUtil = co.get('fileUtil');
		var $timeout = co.get('$timeout');
		log.out("salPdLst page loading!!!");

		/* - init --------------------------------- */

		init();

		/* - public ------------------------------- */
		/**
		 * @method 판매 중지 상품 목록 페이지 이동
		 */
		$scope.selIndex = 0;
		$scope.goSalPdLst = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/");
			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_01").focus();
			},500);

		};
		$scope.goSch = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/03");
		};
		
		$scope.pdfDown = function(item,fileCnt,ttlNm){
			var orgFileNm = "";
			if(fileCnt == "file1"){
				orgFileNm = ttlNm + "약관.pdf";
			}else if(fileCnt == "file2"){
				orgFileNm = ttlNm + "사업방법서.pdf";
			}else if(fileCnt == "file3"){
				orgFileNm = ttlNm + "요약서.pdf";
			}else if(fileCnt == "file4"){
				orgFileNm = ttlNm + "상품설명서.pdf";
			}
/*			orgFileNm= util.replaceAll(orgFileNm,'(', '%28');
			orgFileNm= util.replaceAll(orgFileNm,')', '%29');
			orgFileNm= util.replaceAll(orgFileNm,',', ' ');*/
			log.out("fileCnt",fileCnt);
			log.out("getCrytoData ",util.getCrytoData(item, fileCnt));
			var param = {
			    path: util.getCrytoData(item, fileCnt), //path의 정확한 용도는 모름
			    id: util.getCrytoData(item, fileCnt), //반드시 경로+파일명
			    orgFileName: orgFileNm
			   };
			log.out("param", param);
			   fileUtil.download('/hp/fileDownload.do', param);

		};
		
		$scope.selectPd = function(idx){
			$scope.selIndex = idx;
			$scope.selDtlIndex = null;	
			retrievePdList(idx +1);
			
		};
		
		$scope.selectDtlPd = function(idx, nwPdCd){
			$scope.selDtlIndex = idx;
			retrieveSalPdListForCdNm(nwPdCd);
		};
		
		/* - private ------------------------------ */
		/**
		 * @method retrievePbanLst - 보험금융상품등록부 목록 조회
		 */
		function retrievePdList(srtSq) {
			var param = { 
					notfYn : "N",
					srtSq : srtSq
			};
			bc.retrievePdList(param).then(function(result) {
				log.out(result);
				//prcesResultDivCd 0 이면성공, 1 이면실패
				if(result.header && result.header.prcesResultDivCd == '0'){
					$scope.pdList = result.body.pdList;
					$scope.pdDtlList = result.body.pdDtlList;
					$scope.selectedList = [];
					angular.forEach($scope.pdDtlList, function(info,key) {
						if(info.srtSq == srtSq){
							$scope.selectedList.push(info);
						}
		            });
					
					retrieveSalPdList($scope.selectedList[0]== undefined ? '' : $scope.selectedList[0].cmCommCd);
					angular.copy($scope.pdDtlList,$scope.selectedList);
					//보험상품명 textarea 스크롤 문제
					setTimeout(function(){
						styleFormMethod();
					},10);
					
				} else {					
					//실패시 에러메시지 처리
					alert(result.msg.standMsg);
					return false;
				}
			});
		}
		
		/**
		 * @method retrievePbanLst -판매상품 상품종류별 전체 다운로드 목록 조회
		 */
		function retrieveSalPdList(cmPdDivCd) {
			var param = { 
					cmPdDivCd : cmPdDivCd,
					notfYn : "N",
					bcType : 'SALPD_LST'
			};
			bc.retrieveSalPdList(param).then(function(result) {
				$scope.salPdLst = result.body.salPdList;
				
			});
		}
		
		/**
		 * @method retrievePbanLst -판매상품 상품명별 다운로드 목록 조회
		 */
		function retrieveSalPdListForCdNm(nwPdCd) {
			var param = { 
					notfYn : "N",
					nwPdCd : nwPdCd
			};
			
			bc.retrieveSalPdListForCdNm(param).then(function(result) {
				$scope.salPdLst = result.body.salPdList;
				
			});
		}
		/**
		 * @method init - 초기화
		 */
		function init() { 
			
			retrievePdList('1');
		}
	});
	
	/**
	 * @method salSuspPdSchLstController
	 * @param {o} co - 상품목록/판매상품목록 
	 * @param {o}  - 스코프
	 */
	mz.controller('salSuspPdSchLst', function(co, $scope) {
		var log = co.get('logger').getLogger('salSuspPdSchLst');
		var bc = co.get('bc');
		var location = co.get('location');
		var util = co.get('util');
		var fileUtil = co.get('fileUtil');
		var $timeout = co.get('$timeout');
		
		
		log.out("salSuspPdSchLst page loading!!!");

		/* - init --------------------------------- */

		init();
		$scope.searchKeyword = "";
		$scope.searchErr = false;
		$scope.showSalPdList = false;

		/* - public ------------------------------- */
		/**
		 * @method 판매 중지 상품 목록 페이지 이동
		 */
		$scope.selIndex = 0;
		$scope.goSalPdLst = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/");
			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_01").focus();
			},500);
		};
		$scope.goSuspPdLst = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/02");
			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_02").focus();
			},500);

		};
		
		$scope.pdfDown = function(item,fileCnt,ttlNm){
			var orgFileNm = "";
			if(fileCnt == "file1"){
				orgFileNm = ttlNm + "약관.pdf";
			}else if(fileCnt == "file2"){
				orgFileNm = ttlNm + "사업방법서.pdf";
			}else if(fileCnt == "file3"){
				orgFileNm = ttlNm + "요약서.pdf";
			}else if(fileCnt == "file4"){
				orgFileNm = ttlNm + "상품설명서.pdf";
			}
/*			orgFileNm= util.replaceAll(orgFileNm,'(', '%28');
			orgFileNm= util.replaceAll(orgFileNm,')', '%29');
			orgFileNm= util.replaceAll(orgFileNm,',', ' ');*/
			log.out("fileCnt",fileCnt);
			log.out("getCrytoData ",util.getCrytoData(item, fileCnt));
			var param = {
			    path: util.getCrytoData(item, fileCnt), //path의 정확한 용도는 모름
			    id: util.getCrytoData(item, fileCnt), //반드시 경로+파일명
			    orgFileName: orgFileNm
			   };
			log.out("param", param);
			   fileUtil.download('/hp/fileDownload.do', param);

		};
		$scope.goSch = function() {
			location.go("/disclosure/product-announcement/product-list.do", "/03");
		};
		
		$scope.titleSearch = function() {
			$scope.showSalPdList = true;
			retrieveSalPdSchList();
		};
		
		/* - private ------------------------------ */
		/**
		 * @method retrievePbanLst -판매상품 상품명별 다운로드 목록 조회
		 */
		function retrieveSalPdSchList() {
			var param = { 
					notfYn : "N",
					keyWord: $scope.searchKeyword
			};
			bc.retrieveSalPdSchList(param).then(function(result) {
				$scope.salPdLst = result.body.salPdList;
				
			});
		}
		/**
		 * @method init - 초기화
		 */
		 function init() {

			// 200219 : BHY : 웹접근성 탭 포커스 활성화
			$timeout(function () {
				$("#focus_02").focus();
			},500);
		}
	});
	
	
})(angular, mz);