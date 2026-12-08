/* **********************************************
 * 네임스페이스 생성
*********************************************** */
;(function(window, $){
	'use strict';

	var global = "$utils", nameSpace = "HANWHA.utils", nameSpaceRoot = null;

	function createNameSpace(identifier, module){
		var win = window, name = identifier.split('.'), p, i = 0;

		if(!!identifier){
			for (i = 0; i < name.length; i += 1){
				if(!win[ name[ i ] ]){
					if(i === 0){
						win[ name[ i ] ] = {};
						nameSpaceRoot = win[ name[ i ] ];
					} else {
						win[ name[ i ] ] = {};
					}
				}
				win = win[ name[ i ] ];
			}
		}
		if(!!module){
			for (p in module){
				if(!win[ p ]){
					win[ p ] = module[ p ];
				} else {
					throw new Error("module already exists! >> " + p);
				}
			}
		}
		return win;
	}

	if(!!window[ global ]){
		throw new Error("already exists global!> " + global);
	}

	/* ---------------------------------------------------------------------------
		namespace HANWHA.utils

		* 네임스페이스 생성
		* method namespace
		* memberof HANWHA.utils
		* param {Object} identifier 구분자
		* param {Object} module 네임스페이스 하위로 생성 할 객체
		* return createNameSpace
		* example

			$utils.namespace('a.b.c', {
				functionA: function(){
					console.log("call a!");
				},
				functionB: function {
					console.log("call b!");
				}
			});

			a.b.c.functionA(); // call a!
			a.b.c.functionB(); // call b!
	--------------------------------------------------------------------------- */
	window[ global ] = createNameSpace(nameSpace, {
		namespace : function(identifier, module){
			return createNameSpace(identifier, module);
		}
	});
})(window, jQuery);

var ui;

/* **********************************************
 * HANWHA.common
*********************************************** */
;(function(window, $) {
	'use strict';
	/* ui script 초기화
		@memberof HANWHA.common
	*/
	ui = $utils.namespace('HANWHA.common', {
		/* 레이아웃 : GNB ***************************************************** */
		navGnb : function(){
			var $nav = $('#uiNavGnb');
			var $nav_menu = $nav.find('> li');
			var $nav_menu_el = $nav.find('> li > a');
			var $nav_menu_sub = $nav.find('> li ul a');
			var $nav_menu_area1 = $nav.find('.sub_area');
			var $nav_menu_area2 = $('.banner_gnb');
			var $nav_timer = null;
			var $nav_index = null;
			var $sitemap = $('#uiSitemap');

			//빈노드삭제
			$nav.find("ul").each(function(){
				if($(this).find('>li').length<1){
					$(this).remove();
				}
			});

			//1차메뉴 이벤트설정
			$nav_menu_el
				.on("focus mouseover", function() {
					if(!$sitemap.hasClass('open') && !$('#uiSectionSearch').hasClass('open')){
						clearTimeout($nav_timer);
						$nav.removeClass("menu_on"+($nav_index+1));
						$nav_index = $nav_menu_el.index($(this));
						$nav.addClass("open");
						$nav.addClass("menu_on"+($nav_index+1));
						$nav_menu.removeClass('on');
						$(this).parent('li').addClass('on');
					}
				})
				.on("blur mouseout", function() {
					setGnbTimer();
				});
			
			//2차메뉴 이하 이벤트 설정
			$nav_menu_sub
				.on("focus", function() {
					clearTimeout($nav_timer);
				})
				.on("blur", function() {
					setGnbTimer();
				});

			//GNB기타영역
			$nav_menu_area1
				.on("mouseover", function() {
					clearTimeout($nav_timer);
				})
				.on("mouseout", function() {
					setGnbTimer();
				});

			$nav_menu_area2
				.on("focus mouseover", function() {
					clearTimeout($nav_timer);
				})
				.on("blur mouseout", function() {
					setGnbTimer();
				});

			//GNB 닫기기능
			function setGnbTimer(){
				$nav_timer = setTimeout(function(){
					$nav_menu.removeClass('on');
					$nav.removeClass("open");
					$nav.removeClass("menu_on"+($nav_index+1));
					$nav_index = null;
				},50);
			}
		},
		/* 레이아웃 : TNB / TOP버튼 ***************************************** */
		navTnb : function(){
			//TNB : 기본설정
			$('#aside').addClass('on');
			var $nav = $('#aside .linemap .select_list');
			var $nav_menu = $nav.find('a');
			var $nav_timer = null;

			$nav.each(function(){
				$plugin.selectlist($(this));
			});

			//TNB : 이벤트설정
			$nav_menu.on("focus mouseover", function() {
				clearTimeout($nav_timer);
				$(this).parents('ul').eq(0).find('>li > a').removeClass('active');
				$(this).addClass('active');
			});

			$nav_menu.on("blur mouseout", function() {
				$nav_timer = setTimeout(function(){
					$nav_menu.removeClass('active');
					$('.select_on').removeClass('select_on');
				},400);
			});

			/* TNB : 확대축소 */
			var $btn_zoom1 = $('#uiZoomBtn1');
			var $btn_zoom2 = $('#uiZoomBtn2');
			var $zoom_text = $('#uiZoomText');
			var $zoom_cnt = 5;
			var $zoom_value = new Array("75%","80%","85%","90%","95%","100%","105%","110%","115%","120%","125%","130%","135%","140%","145%","150%");

			$btn_zoom1.on("click", function() {
				resetZoomDoc(true);
			});

			$btn_zoom2.on("click", function() {
				resetZoomDoc(false);
			});

			function resetZoomDoc(modevalue){
				if(modevalue){
					$zoom_cnt ++;
					if($zoom_cnt>=$zoom_value.length){
						$zoom_cnt = $zoom_value.length-1;
						alert("150% 초과 비율은 제한됩니다.");
					}
				}else{
					$zoom_cnt --;
					if($zoom_cnt<0){
						$zoom_cnt = 0;
						alert("75% 미만 비율은 제한됩니다.");
					}
				}

				if($.browser.className=="msie8"){
					document.body.style.zoom = $zoom_value[$zoom_cnt];
					$zoom_text.text($zoom_value[$zoom_cnt].replace('%',''));
				}else{
					for(var i in $zoom_value){
						$('body').removeClass("zoom"+$zoom_value[i].replace('%',''));
					}
					$('body').addClass("zoom"+$zoom_value[$zoom_cnt].replace('%',''));
					$zoom_text.text($zoom_value[$zoom_cnt].replace('%',''));
				}
			}
		},
		/* 레이아웃 : 퀵메뉴 / TOP버튼 ************************************** */
		navQuick : function(){
			var $btn_top = $('#asideQuick .nav_top');

			$(document).on("click",'.btn_top',function(e){
				e.preventDefault();
				$('html,body').animate({scrollTop : $($(this).attr('href')).offset().top},200);
			});

			$(window).on('scroll resize',function(e){
				if($(window).scrollTop() >= $(document).outerHeight(true) - $(window).outerHeight(true) - ($('#footer').outerHeight(true))){
					var new_position = $('#footer').outerHeight(true) - ($(document).outerHeight(true) -  ($(window).scrollTop() + $(window).outerHeight(true))) + 16;
					$btn_top.css({
						'bottom' : new_position
					});

					if($('.nav_mymenu').length>0){
						if(new_position + $btn_top.outerHeight() >= $(window).height() - $('.nav_mymenu').position().top - $('.nav_mymenu').outerHeight()) $btn_top.addClass("off");
						else $btn_top.removeClass("off");
					}
				}else{
					$btn_top.css({ 'bottom' : 20}).removeClass('off');
				}
			});

			/* 퀵메뉴 토글기능 */
			$plugin.togglecon($('.nav_mymenu dt'),{
				toggle_type : 'toggle',
				selector_group : true,
				selector_btn: '>a',
				selector_con: 'dd',
				callback_before : function(){
					$('.nav_mymenu').addClass('open');
				},
				callback_after : function(){
					if($('.nav_mymenu dt.on').length<1){
						$('.nav_mymenu').removeClass('open');
					}
				}
			});
		},
		/* 레이아웃 : 상단고정 *********************************************** */
		scrollFixed : function(){
			var $base_position = 0;
			var $base_scroll = $('#header').height();
			var $base_height = 0;
			var $sub_position = 0;
			var $sub_el = $('.page_submain .section_visual').eq(0);

			if($('#container').length) $base_position = $('#container').offset().top;

			scrollReposition();

			$(window).on('scroll',function(e){
				scrollReposition();
			});

			function scrollReposition(){
				//브라우저스크롤 발생시 : scroll 클래스
				if($(window).scrollTop() >= $base_scroll){
					$('body').addClass('scroll');
				}else{
					$('body').removeClass('scroll');
				}

				//TNB 상단위치시 : scrolling 클래스
				if($('#container').length){
					if($('#wrapper').hasClass('scrolling')){
						if($(window).scrollTop() <= $base_position){
							$('#wrapper').removeClass('scrolling');
						}
					}else{
						//if($(window).scrollTop() >= $('#aside').outerHeight() + $('#aside').offset().top){
						if($(window).scrollTop()> $('#header').outerHeight(true) && $(window).scrollTop() >= $('#container').offset().top){
							$base_position = $('#container').offset().top;
							//$('#header .logo').css({"opacity":0}).animate({opacity : 1},500);

							$('#wrapper').addClass('scrolling');
							/*
							$('#aside').stop().css({'marginTop' : -$('#aside').outerHeight()/2}).animate({
								marginTop : 0
							},400);
							*/
						}
					}
				}

				//서브메인 비주얼영역 기준 스크롤: fixedscroll 클래스
				if($('#content').hasClass("page_submain")){
					if($('#wrapper').hasClass('fixedscroll')){
						if($(window).scrollTop() <= $sub_position){
							$('#wrapper').removeClass('fixedscroll');
						}
					}else{
						if($(window).scrollTop() >= $sub_el.offset().top + $sub_el.outerHeight(true)){
							$sub_position = $sub_el.offset().top + $sub_el.outerHeight(true);
							$('#wrapper').addClass('fixedscroll');
						}
					}
				}
			}

			$(document).on("click",'.list_navi a',function(e){
				e.preventDefault();
				ui.targetScroll($($(this).attr('href')));
			});
		},
		/* 테이블 summary 설정 ********************************************* */
		setTableSummary : function(){
			$("table").each(function() {
				var $this    = $(this),
					thText   = "",
					count    = 0,
					thLength = $this.find("th").length,
					thList = null;
				

				if( !$this.hasClass("ui_summary_on") ) {

					if($this.find('thead').length>0){
						thList = $this.find("thead th");
					}else{
						thList = $this.find("th");
					}
					thList.each(function() {
						var $this = $(this);
						count += 1;
						thText += $this.text() + ( thLength === count ? "": ", " );
					});

					$this.attr("summary", $this.find('caption').eq(0).text()+"("+thText+")").addClass("ui_summary_on");
				}
			});
		},
		/* 폼객체 : 셀렉트박스 디자인 **************************************** */
		selectBoxCall : function(){
			$('.select_list:not(.link), .select_list2:not(.link) ').each(function(){
				if(!$(this).attr("id")){
					$plugin.selectlist($(this),{
						selectType : 'form',
						selectEvent : 'button'
					});
				}
			});

			$('.select_list.link, .select_list2.link').each(function(){
				if(!$(this).attr("id")){
					$plugin.selectlist($(this));
				}
			});
		},
		/* 폼객체 :  placeholder 기능 : 타이틀형 ****************************** */
		setPlaceholder : function(){
			$('.placeholder').each(function(){
				if($(this).val()=="" || $(this).val()==$(this).attr("title")){
					$(this).val($(this).attr("title"));
					$(this).addClass("holder_on");
				}
			});

			$(document).on('blur', '.placeholder', function(){
				if($(this).val()==$(this).attr("title") || $(this).val()==""){
					$(this).val($(this).attr("title"));
					$(this).addClass("holder_on");
				}
			});

			$(document).on('focus', '.placeholder:not([readonly="readonly"])', function(){
				if($(this).val()==$(this).attr("title")){
					$(this).val("");
					$(this).removeClass("holder_on");
				}
			});
		},
		/* 폼객체 :  placeholder 기능 : label형 ******************************** */
		setFormholder : function(){
			$('.placetext').each(function(){
				if($(this).val()!="") $(this).addClass("valueon");
				else $(this).removeClass("valueon");
			});
			$(document).on('focus click', 'input.placetext, textarea.placetext', function(){
				if($(this).val()=="") $(this).addClass("labelon");
				else $(this).addClass("valueon");
			})
			.on('keyup change', 'input.placetext, textarea.placetext', function(){
				if($(this).val()==""){
					$(this).removeClass("valueon");
				}
				else{
					$(this).addClass("valueon");
					$(this).addClass("labelon");
				}
			})
			.on('blur', 'input.placetext, textarea.placetext', function(){
				if($(this).val()==""){
					$(this).removeClass("valueon");
					$(this).removeClass("labelon");
				}
				else{
					$(this).addClass("valueon");
					$(this).addClass("labelon")
				}
			})

			$(document).on('click', '.form_holder > label', function(){
				$('#'+$(this).attr('for')).focus();
			});
		},
		/* 폼객체 : 파일업로드 디자인 **************************************** */
		selFormFile : function(){
			$('input[type="file"]').each(function(){
				if($.browser.name=="firefox"){
					$('label[for="'+$(this).attr("id")+'"]').unbind("click.hanwha").bind("click.hanwha",function(){
						$("#"+$(this).attr("for")).trigger("click");
					});
				}
			});
			$('input[type="file"]')
				.unbind("change.hanwha").bind("change.hanwha", function() {
					if($(this).val()) $('label[for="'+$(this).attr("id")+'"]').addClass("on");
					else $('label[for="'+$(this).attr("id")+'"]').removeClass("on");
					$(this).next(".name").text($(this).val());
				});
		},
		/* 폼객체 : 라디오,체크박스 : IE8이하 디버깅용 *********************** */
		setFormCheck : function(){
			$('input:checked').parent('label').addClass('on');
			$('input:not(:checked)').parent('label').removeClass('on');

			$('input:disabled').parent('label').removeClass('on').addClass('disabled');
			$('input:not(:disabled)').parent('label').removeClass('disabled');

			$(document).on('click', 'input[type="radio"], input[type="checkbox"]', function(){
				var $that = $(this);
				if ($that.is('input[type="checkbox"]')) {
					if($that.prop('checked')) $that.parent().addClass('on');
					else $that.parent().removeClass('on');
				} else if ($that.is('input[type="radio"]')) {
					$('input[name="'+ $that.attr('name') +'"]').each(function() {
						if (this == $that[0]) $(this).parent().addClass('on');
						else $(this).parent().removeClass('on');
					});
				}
			})
			.on('focus', 'input[type="radio"], input[type="checkbox"]', function() {
				$(this).parent().addClass('focus');
			})
			.on('blur', 'input[type="radio"], input[type="checkbox"]', function() {
				$(this).parent().removeClass('focus');
			});
		},
		/* 폼객체 : 스크롤박스디자인 ***************************************** */
		customScrollbar : function(){
			//세로스크롤
			var $targets = $(".custom-scroll");

			$targets.each(function() {
				var $this = $(this);
				$this.mCustomScrollbar({theme:"minimal-dark"});
			});

			//가로스크롤
			var $targets2 = $(".wrap_scroll");

			$targets2.each(function() {
				var $this = $(this);
				$this.mCustomScrollbar({axis : "x",theme:"minimal-dark"});
			});
		},
		/* 폼객체 : datepicker ************************************************* */
		setDatepicker : function(){
			$(".form_date").each(function(){
				if(!$(this).attr("id")){
					var $that= $(this);
					var $buttonText = $that.find(">.hd").text();
					if($that.find("input.text").length>1){
						$(this).find("input.text").eq(0).datepicker({
							dateFormat : "yy.mm.dd",
							showOn: "button",
							showOtherMonths : true,
							showMonthAfterYear : true,
							showButtonPanel: true,
							changeYear : true,
							changeMonth : true,
							maxDate : "+1y",
							dayNamesMin : ['일','월','화','수','목','금','토'],
							monthNamesShort : ['01','02','03','04','05','06','07','08','09','10','11','12'],
							buttonText : $buttonText+" 검색시작일 달력으로 선택<span></span>",
							onClose: function( selectedDate ) {
								$that.find("input.text").eq(1).datepicker( "option", "minDate", selectedDate );
								$(this).removeClass("blank");
							}
						});
						$(this).find( "input.text").eq(1).datepicker({
							dateFormat : "yy.mm.dd",
							showOn: "button",
							showOtherMonths : true,
							showMonthAfterYear : true,
							showButtonPanel: true,
							changeYear : true,
							changeMonth : true,
							maxDate : "+1y",
							dayNamesMin : ['일','월','화','수','목','금','토'],
							monthNamesShort : ['01','02','03','04','05','06','07','08','09','10','11','12'],
							buttonText : $buttonText+"검색종료일 달력으로 선택<span></span>",
							onClose: function( selectedDate ) {
								$that.find("input.text").eq(0).datepicker( "option", "maxDate", selectedDate );
								$(this).removeClass("blank");
							}
						});
					}else{
						$that.find("input.text").eq(0).datepicker({
							dateFormat : "yy.mm.dd",
							showOn: "button",
							showOtherMonths : true,
							showMonthAfterYear : true,
							showButtonPanel: true,
							changeYear : true,
							changeMonth : true,
							yearRange : "1900 : 2026",
							maxDate : "+1y",
							dayNamesMin : ['일','월','화','수','목','금','토'],
							monthNamesShort : ['01','02','03','04','05','06','07','08','09','10','11','12'],
							buttonText : $buttonText+" 달력으로 선택<span></span>"
						});
					}
				}
			});
		},
		/* 폼객체 : 선택값에 의한 디스플레이 설정 ************************** */
		formDisplayControl : function(obj){
			var form_el = obj;
			if(obj.eq(0).prop("type")=="radio"){
				$(document).on("click", form_el, function(event) {
					$('[class*="ui_'+form_el.prop("name")+'_"]').removeClass('on');
				
					form_el.each(function(){
						if($(this).prop("checked")){
							$('.ui_'+$(this).prop("name")+'_'+$(this).val()).addClass('on');
						}
					});
				});
			}else{
				$(document).on("click", form_el, function(event) {
					if($(this).prop("checked")){
						$('.ui_'+$(this).prop("name")+'_'+$(this).val()).addClass('on');
					}else{
						$('.ui_'+$(this).prop("name")+'_'+$(this).val()).removeClass('on');
					}
				});
			}
		},
		/* 스크롤 : 객체영역 스크롤이동 ************************************* */
		targetScroll : function(obj){
			$('html,body').animate({scrollTop : obj.offset().top - 50},300);
		},
		/* 레이어 : 툴팁호출 ************************************************** */
		setTooltip : function(){
			$(".pop_tooltip").each(function(){
				$plugin.popmodal($('#'+$(this).attr('id')),{
					position_target : true,
					overlay : false,
					modal_type : 'tooltip'
				});
			});

			$(".ui_pop_autocall").each(function(){
				$plugin.popmodal($('#'+$(this).attr('id')));
			});

			$plugin.togglecon($('.wrap_tooltip'),{
				selector_btn : 'dt > a',
				selector_close : '.ui-close'
			});
		},
		/* init reload : 동적생성 컨텐츠중 재호출이 필요한 함수 *************/
		initReload : function(){
			ui.customScrollbar();
			ui.setDatepicker();
			ui.setFormCheck();
			ui.setPlaceholder();
			ui.setFormholder();
		},
		/* ui.init ************************************************************* */
		init: function() {
			/* body addClass : css디버깅용 */
			if($.browser.name == 'msie'){
				$('body').addClass("msie "+$.browser.className);
			} else {
				$('body').addClass($.browser.name);
			}
			ui.navQuick();
			ui.scrollFixed();
			ui.setDatepicker();
			ui.setTableSummary();
			ui.selectBoxCall();
			ui.customScrollbar();
			ui.setPlaceholder();
			ui.setFormholder();
			ui.selFormFile();
			ui.setFormCheck();
			ui.setTooltip();
			//가이드용
			if($("#header").children().length<1){
				ui.navTnb();
			}
		}
	});
	$(document).ready(ui.init);
} )(window, jQuery);

/* **********************************************
 * PLUGIN [popmodal]
 * 레이어팝업
*********************************************** */
;(function(window, $){
	'use strict';
	var short = '$plugin';

	window[short] = window['$utils'].namespace('HANWHA.plugins', {
		popmodal : function(element, options){
			var version = "0.0.1",
				pluginName = "publish.popmodal",
				methods = {},
				el = element,
				el_idvalue = element.attr('id'),
				el_ev = $('[href="#'+el_idvalue+'"]'),
				length = el.size(),
				pops = [],
				popmodals,
				defaults = {
					overlay : true,
					overlay_fixed : false,
					overlay_click : false,
					class_overlay : "modal_overlay",
					class_open : "open",
					selector_close : '.ui-close',
					selector_return : false,
					position_top : null,
					position_target : false,
					position_auto : true,
					load_display : false,
					load_img : false,
					load_animation : false,
					load_only : false,
					load_only_expect : false,
					scroll_doc : true,
					auto_focus : true,
					modal_type : "modal",
					callback_before: null,
					callback_load : null,
					callback_after: null
				};

			if (length < 1) return;
			if (length > 1){
				el.each(function(i, tar){
					pops.push(window[short].popmodal($(tar), options));
				});
				return pops;
			}
			if (el.data(pluginName)) return;

			/* ---------------------------------------------------------------------------
				popmodal.init : 초기화
			--------------------------------------------------------------------------- */
			methods.init = function(){
				methods.initVars();
				methods.initEvent();
				//methods.validation();
			};

			/* ---------------------------------------------------------------------------
				popmodal.initVars : 변수선언
			--------------------------------------------------------------------------- */
			methods.initVars = function(){
				el.options = $.extend({}, defaults, options);
				el.vars = {
					id : pluginName + "-" + new Date().getTime(),
					pop : null,
					pop_ev : null,
					pop_close : null,
					popWidth : null,
					popHeight : null,
					modal : null,
					modalTop : null,
					active : false,
					overflow : null,
					docFlag : false
				};
			};

			/* ---------------------------------------------------------------------------
				popmodal.initEvent : 이벤트선언
			--------------------------------------------------------------------------- */
			methods.initEvent = function(){
				el.vars.pop = $("#"+el_idvalue);

				$(document).on("click.popmodal", 'a[href="#'+el_idvalue+'"]', function(event) {
					event.preventDefault();
					var href = el_ev.filter("a").attr("href") || el_ev.find("a").attr("href");
					el.vars.pop_ev = $(this);

					if(el.options.modal_type=="toggle"){
						if(!methods.display()){
							if (typeof el.options.callback_before === 'function'){
								if(!el.options.callback_before.call(el.vars.pop_ev)) return;
							};
							methods.pop();
						}else{
							el.vars.pop_close.trigger('click');
						}
					}else{
						if(!methods.display()){
							if (typeof el.options.callback_before === 'function'){
								if(!el.options.callback_before.call(el.vars.pop_ev)) return;
							};
							methods.pop();
						}
					}
				});

				if(el.options.load_display){
					if (typeof el.options.callback_before === 'function'){
						if(!el.options.callback_before.call(el.vars.pop_ev)) return;
					};
					methods.popCall();
				}
			};

			/* ---------------------------------------------------------------------------
				popmodal.validation :
			--------------------------------------------------------------------------- */
			methods.validation = function(){
			};

			/* ---------------------------------------------------------------------------
				popmodal.pop : 팝업호출
			--------------------------------------------------------------------------- */
			methods.pop = function(){
				//사이즈
				el.vars.overflow = $("body").css("overflow");
				el.vars.popWidth = el.vars.pop.width();
				el.vars.popHeight = el.vars.pop.height();
				el.vars.active = true;

				if(el.options.load_only){
					popmodals.each(function(index){
						if(popmodals[index]!=el && !popmodals[index].options.load_only_expect){
							popmodals[index].closeOutput();
						}
					});
				}

				if(el.options.modal_type=="tooltip"){
					//외부영역 클릭시 닫기
					$(document).on('click.modalcon', function(e){
						if(!$(e.target).closest(el.vars.this_btn).length && !$(e.target).closest(el.vars.pop_ev).length) {
							el.vars.docFlag = true;
							methods.popHide();
						}
					});

					/*
					popmodals.each(function(index){
						if(popmodals[index]!=el && popmodals[index].options.modal_type=="tooltip"){
							popmodals[index].closeOutput();
						}
					});
					**/
				}

				//팝업오픈
				methods.popShow();

				//리사이즈
				$(window).resize(function(){
					methods.setResize();
				});

				if(el.options.overlay_fixed){
					$(window).on("scroll",function(){
						if (!!el.vars.modal){
							el.vars.modal.css({ marginTop : $(window).scrollTop()*(-1) });
						}
					});
				}

			};
			/* ---------------------------------------------------------------------------
				popmodal.pop : 팝업호출 콜함수
			--------------------------------------------------------------------------- */
			methods.popCall = function(){
				el.vars.pop = el;
				if(el.options.selector_return) el.vars.pop_ev = $(el.options.selector_return);
				methods.pop();
			};
			/* ---------------------------------------------------------------------------
				popmodal.popShow : 팝업오픈
			--------------------------------------------------------------------------- */
			methods.popShow = function(){
				if(el.options.load_only_expect){
					$('body').addClass('ui-banner-open');
				}

				if(el.options.load_animation){
					el.vars.pop.delay(10).slideDown(0,function(){
						$(this).addClass(el.options.class_open);
					});
				}else{
					el.vars.pop.addClass(el.options.class_open);
				}
				if(el.vars.pop_ev!=null) el.vars.pop_ev.addClass(el.options.class_open);
				methods.setResize();

				//모달생성
				methods.modalCreate();

				//닫기버튼 이벤트 설정
				if (!!el.options.selector_close){
					el.vars.pop_close = el.find(el.options.selector_close);
					if(el.vars.pop_close){
						if(el.options.auto_focus) el.vars.pop_close.eq(0).focus();
						else $(el.vars.pop).focus();
					}
					el.vars.pop_close.on("click.popmodal", function(event){
						event.preventDefault();
						methods.close();
					});
				}

				//바닥페이지 스크롤설정
				if(!el.options.scroll_doc) $('body').on('touchmove.Modal', function(e){e.preventDefault()});

				//이미지컨텐츠 로드후 리사이즈 설정
				if(el.options.load_img){
					el.vars.pop.find("img").load(function(){
						methods.setResize();
					});
				}

				//스크롤레이어의 경우 함수호출
				if(el.vars.pop.find('.content.custom-scroll:not(.mCustomScrollbar)').length>0){
					el.vars.pop.find('.content.custom-scroll:not(.mCustomScrollbar)').mCustomScrollbar({theme:"minimal-dark"});
				}

				//콜백함수
				if (typeof el.options.callback_load === 'function'){
					el.options.callback_load.call(el.vars.pop);
				};
			};
			/* ---------------------------------------------------------------------------
				popmodal.setResize : 팝업사이즈설정
			--------------------------------------------------------------------------- */
			methods.setResize = function(){
				if(el.options.position_auto){
					var browser_width = $(window).width();
					var browser_height = $(window).height();
					var layer_width = el.vars.pop.outerWidth();
					var layer_height = el.vars.pop.outerHeight();
					var margin_left = Math.floor(layer_width /2) * (-1) + 'px';
					var position_top = $(window).scrollTop() + ((browser_height-layer_height)/2);

					var margin_left = (-1)*(layer_width/2);

					if(browser_height<=layer_height) position_top = $(window).scrollTop();
					if(el.options.position_top) position_top  = el.options.position_top + $(window).scrollTop();
					//position_top  = el.options.position_top;

					if(el.options.position_target){
						var position_left = el.vars.pop_ev.offset().left;

						if(el.vars.pop_ev.offset().left+el.vars.pop.outerWidth()>$(window).width()){
							position_left = position_left - ((el.vars.pop_ev.offset().left+el.vars.pop.outerWidth())-$(window).width());
						}

						el.vars.pop.css({
							"top" : el.vars.pop_ev.offset().top,
							//"left" : el.vars.pop_ev.position().left + el.vars.pop_ev.outerWidth(true)
							"left" : position_left
						});
					}else{
						el.vars.pop.css({
							"top" : position_top,
							"marginLeft" : margin_left
						});
					}
				}
			};
			/* ---------------------------------------------------------------------------
				el.close : 외부호출 : 닫기
			--------------------------------------------------------------------------- */
			el.closeOutput = function(){
				methods.popHide();
			};
			/* ---------------------------------------------------------------------------
				el.close : 외부호출 : 열기
			--------------------------------------------------------------------------- */
			el.openOutput = function(etarget){
				if(etarget){
					if(etarget.tagName=="SPAN") etarget = $(etarget).parent();
					el.vars.pop_ev = $(etarget);
				}
				methods.popCall();
			};
			/* ---------------------------------------------------------------------------
				el.openCheck : 팝업오픈상태
			--------------------------------------------------------------------------- */
			el.openCheck = function(){
				return methods.display();
			};
			methods.display = function(){
				return el.vars.active;
			};
			/* ---------------------------------------------------------------------------
				popmodal.close : 팝업닫기호출
			--------------------------------------------------------------------------- */
			methods.close = function(){
				if (typeof el.options.callback_after === 'function'){
					el.options.callback_after.call();
				};
				methods.popHide();
			};
			/* ---------------------------------------------------------------------------
				popmodal.popHide : 팝업닫기
			--------------------------------------------------------------------------- */
			methods.popHide = function(){
				$(window).off("resize.popmodal");

				if(el.options.load_only_expect){
					$('body').removeClass('ui-banner-open');
				}

				if (!!el.vars.pop){
					if(el.options.load_animation){
						el.vars.pop.slideUp(function(){
							$(this).removeClass(el.options.class_open);
						});
					}else{
						el.vars.pop.removeClass(el.options.class_open);
					}
					if(el.vars.pop_ev!=null) el.vars.pop_ev.removeClass(el.options.class_open);
				}

				methods.modalRemove();

				if (!!el.vars.this_close){
					el.vars.this_close.off("click.popmodal");
				}
				el.vars.active = false;

				if(!el.vars.docFlag){
					if(!!el.vars.pop_ev) el.vars.pop_ev.focus();
				}else{
					el.vars.docFlag = false;
				}

				if(!el.options.scroll_doc) $('body').unbind('touchmove.Modal');
			};
			/* ---------------------------------------------------------------------------
				popmodal.modalCreate : 모달생성
			--------------------------------------------------------------------------- */
			methods.modalCreate = function(zindex){
				if (!!el.options.overlay){
					var id = el_idvalue + "Overlay";
					if(!el.vars.modal){
						var modal_el = $('<div id="' + id + '" class="'+el.options.class_overlay+'"></div>')
						el.before(modal_el);
						el.vars.modal = modal_el;

						el.vars.modal = el.vars.modal.css({
							"width" : $(document).width(),
							"height" : $(document).height()
						});

						if(el.options.overlay_fixed){
							el.vars.modal.css({ marginTop : $(window).scrollTop()*(-1) });
						}

						if(el.options.overlay_click){
							el.vars.modal.on("click.popmodal", function(event){
								methods.close();
							});
						}
					}
				}

				if(!el.options.overlay && el.options.overlay_click){
					$(document).on('click.popmodal', function(e){
						if (!$(e.target).closest(el.vars.pop).length && !$(e.target).closest(el.vars.pop_ev).length) {
							methods.close();
						}
					});
				}
			};
			/* ---------------------------------------------------------------------------
				popmodal.modalRemove : 모달삭제
			--------------------------------------------------------------------------- */
			methods.modalRemove = function(){
				if (!!el.vars.modal){
					el.vars.modal.off("click.popmodal");
					el.vars.modal.remove();
					el.vars.modal = null;
				}
			};

			methods.init();

			popmodals = $(document).data(pluginName);
			if (!popmodals){
				popmodals = $([]);
			}

			if ($.inArray(el, popmodals) === -1){
				popmodals.push(el);
			}
			$(document).data(pluginName, popmodals);
			el.data(pluginName, el);
			return el;
		}
	});
})(window, jQuery);

/* **********************************************
 * PLUGIN [togglecon]
 * 토글형컨텐츠
*********************************************** */
;(function(window, $){
	'use strict';
	var short = '$plugin';

	window[short] = window['$utils'].namespace('HANWHA.plugins', {
		togglecon : function(element, options){
			var version = "0.0.1",
				pluginName = "publish.togglecon",
				methods = {},
				el = element,
				length = el.size(),
				toggles = [],
				togglecons,
				defaults = {
					toggle_type : 'toggle',
					selector : "",
					selector_group : false,
					selector_btn : '.ui-toggle-btn',
					selector_con : '.ui-toggle-con',
					selector_close : '.ui-toggle-close',
					event_btn : 'click',
					doc_event : false,
					class_open : "on",
					auto_scroll : false,
					load_animation : false,
					txt_state : false,
					txt_state_open : "열기",
					txt_state_close : "닫기",
					callback_before : null,
					callback_after : null
				};

			if (length < 1) return;
			if (length > 1){
				el.each(function(i, tar){
					toggles.push(window[short].togglecon($(tar), options));
				});
				return toggles;
			}
			if (el.data(pluginName)) return;

			/* ---------------------------------------------------------------------------
				togglecon.init : 초기화
			--------------------------------------------------------------------------- */
			methods.init = function(){
				methods.initVars();
				methods.initEvent();
			};

			/* ---------------------------------------------------------------------------
				togglecon.initVars : 변수설정
			--------------------------------------------------------------------------- */
			methods.initVars = function(){
				el.options = $.extend({}, defaults, options);
				el.vars = {
					this_group : null,
					this_wrapper : null,
					this_btn : null,
					this_con : null,
					this_close : null
				};
			};

			/* ---------------------------------------------------------------------------
				togglecon.initEvent : 이벤트설정
			--------------------------------------------------------------------------- */
			methods.initEvent = function(){
				el.vars.this_wrapper = el;

				/* 포커스 */
				if(el.options.event_btn=="focus"){
					$(el.find(el.options.selector_btn)).on('focus mouseover', function(event) {
						el.vars.this_btn = $(this);
						if(el.options.selector_con=="#href") el.vars.this_con = $(this).attr("href");
						else el.vars.this_con = el.find(el.options.selector_con);
						methods.conShow();
					}).on('click', function(event) {
						//event.preventDefault();
					});

					if(!el.options.selector_group){
						$(el.find(el.options.selector_btn)).on('blur mouseout', function(event) {
							methods.conHide();
						});
					}
				}else{
					$(el.find(el.options.selector_btn)).on('click.togglecon', function(event) {
						event.preventDefault();
						el.vars.this_btn = $(this);

						if(el.options.selector_con=="#href"){
							el.vars.this_con = $(this).attr("href");
						}else{
							el.vars.this_con = el.find(el.options.selector_con);
						}

						if(el.options.toggle_type=="form"){
							if($(this).val()=="Y"){
								methods.conShow();
							}else{
								methods.conHide();
							}
						}else{
							if (!el.vars.this_wrapper.hasClass(el.options.class_open) || el.options.toggle_type=="tab") {
								methods.conShow();
							} else {
								methods.conHide();
							}
						}
					});
				}

				//컨텐츠 내부 닫기기능
				if (!!el.options.selector_close){
					el.vars.this_close = el.vars.this_wrapper.find(el.options.selector_close);
					el.vars.this_close.on("click.togglecon", function(event){
						//event.preventDefault();
						methods.conHide();
						$(el.vars.this_btn).focus();
					});
				}

				if(el.options.txt_state && el.vars.this_wrapper.hasClass(el.options.class_open)){
					$(el.find(el.options.selector_btn)).each(function(){
						$(this).attr('title',$(this).attr('title').replace(el.options.txt_state_open,el.options.txt_state_close));
					});
				}
				//$(el.find(el.options.selector_btn));
			};

			/* ---------------------------------------------------------------------------
				togglecon.conShow : 열기
			--------------------------------------------------------------------------- */
			methods.conShow = function(){

				if(el.options.selector_group){
					//if(el.options.selector){
					//	$(el.options.selector).removeClass(el.options.class_open);
					//}else{
						el.vars.this_wrapper.siblings().removeClass(el.options.class_open);
					//}
					if(el.options.txt_state){
						el.vars.this_wrapper.siblings().find(el.options.selector_btn).each(function(){
							$(this).attr('title',$(this).attr('title').replace(el.options.txt_state_close,el.options.txt_state_open));
							$(this).html($(this).html().replace(el.options.txt_state_close,el.options.txt_state_open));
						});
					}
				}

				if(el.options.load_animation){
					el.vars.this_con.delay(10).slideDown(400,function(){
						el.vars.this_wrapper.addClass(el.options.class_open);
					});
				}else{
					el.vars.this_wrapper.addClass(el.options.class_open);
				}

				if (typeof el.options.callback_before === 'function'){
					el.options.callback_before.call(el);
				};

				if(el.options.txt_state){
					el.vars.this_btn.attr('title',el.vars.this_btn.attr('title').replace(el.options.txt_state_open,el.options.txt_state_close));
					el.vars.this_btn.html(el.vars.this_btn.html().replace(el.options.txt_state_open,el.options.txt_state_close));
				}

				if(el.options.selector_con=="#href"){
					$(el.vars.this_con).addClass(el.options.class_open);
					el.vars.this_wrapper.siblings().find(el.options.selector_btn).each(function(){
						$($(this).attr('href')).removeClass(el.options.class_open);
					});
				}

				if(el.options.toggle_type=="position"){
					if($(el.vars.this_con).hasClass('bottom')){
						var position_left = $(el.vars.this_btn).position().left - ($(el.vars.this_con).outerWidth(true)/2) + 5;
						var position_top = $(el.vars.this_btn).position().top - ($(el.vars.this_con).outerHeight(true));
						//if(position_left<0) position_left = 0;
					}else{
						var position_left = $(el.vars.this_btn).position().left + $(el.vars.this_btn).outerWidth(true) + 5;
						var position_top = $(el.vars.this_btn).position().top;
					}
					$(el.vars.this_con).css({
						left : position_left,
						top : position_top
					});
				}

				if(el.options.auto_scroll){
					var scroll_value = $(el.vars.this_btn).offset().top - 180;
					$('html,body').delay(100).animate({scrollTop : scroll_value},400);
				}

				//외부영역 클릭시 닫기
				if(el.options.doc_event){
					$(document).on('click.togglecon', function(e){
						if(!$(e.target).closest(el.vars.this_btn).length) {
							methods.conHide();
						}
					});
				}
			};
			/* ---------------------------------------------------------------------------
				togglecon.conHide : 컨텐츠닫기
			--------------------------------------------------------------------------- */
			methods.conHide = function(){

				el.vars.this_wrapper.removeClass(el.options.class_open);

				if (typeof el.options.callback_after === 'function'){
					el.options.callback_after.call(el);
				};

				if(el.options.txt_state){
					el.vars.this_btn.attr('title',el.vars.this_btn.attr('title').replace(el.options.txt_state_close,el.options.txt_state_open));
					el.vars.this_btn.html(el.vars.this_btn.html().replace(el.options.txt_state_close,el.options.txt_state_open));
				}

				if(el.options.selector_con=="#href"){
					$(el.vars.this_con).removeClass(el.options.class_open);
				}

				/*
				if (el.vars.this_close){
					el.vars.this_close.off("click.togglecon");
				}
				*/
			};

			methods.init();

			togglecons = $(document).data(pluginName);

			if (!togglecons){
				togglecons = $([]);
			}

			if ($.inArray(el, togglecons) === -1){
				togglecons.push(el);
			}
			$(document).data(pluginName, togglecons);
			el.data(pluginName, el);
			return el;
		}
	});
})(window, jQuery);

/***********************************************
 * PLUGIN [selectlist]
 *셀렉트박스형 목록
************************************************/
;(function(window, $){
	'use strict';
	var short = '$plugin';

	window[short] = window['$utils'].namespace('HANWHA.plugins', {
		selectlist : function(element, options){
			var version = "0.0.1",
				pluginName = "publish.selectlist",
				methods = {},
				el = element,
				length = el.size(),
				toggles = [],
				selectlists,
				defaults = {
					selectType : "link",	//link, form
					containerClass : "select_list",
					onClass : "select_on",
					focusClass : "focus",
					headline : ".headline",
					headlineDefault : false,
					list : "ul",
					selectEl : "li",
					selectEvent : "a",	//a / button
					selectedClass : "selected",
					listWidth : 158,
					callBack : null,
					focusFlag : false
				};

			if (length < 1) return;
			if (length > 1){
				el.each(function(i, tar){
					selectlists.push(window[short].selectlist($(tar), options));
				});
				return selectlists;
			}
			if (el.data(pluginName)) return;

			/* ---------------------------------------------------------------------------
				selectlist.init : 초기화
			--------------------------------------------------------------------------- */
			methods.init = function(){
				methods.initVars();
				methods.initEvent();
			};

			/* ---------------------------------------------------------------------------
				selectlist.initVars : 변수설정
			--------------------------------------------------------------------------- */
			methods.initVars = function(){
				el.options = $.extend({}, defaults, options);
				el.vars = {
					this_headline : null,
					this_list : null,
					this_list_option : null,
					this_list_option_e : null,
					this_form : null
				};
			};

			/* ---------------------------------------------------------------------------
				selectlist.initEvent : 이벤트설정
			--------------------------------------------------------------------------- */
			methods.initEvent = function(){
				//기본설정
				var $selected_index = 0;

				el.vars.this_headline = el.find(el.options.headline).eq(0);
				el.vars.this_list = el.find(el.options.list);
				el.vars.this_list_option = el.find(el.options.list).find(el.options.selectEl);
				el.vars.this_list_option_e = el.find(el.options.list).find(el.options.selectEvent);
				el.vars.this_form = el.find('input[type="hidden"]').eq(0);

				var default_text = "";

				if(el.options.selectType=="form"){
					if(el.vars.this_form.val()!="" && el.vars.this_list_option.find('button[name="'+el.vars.this_form.val()+'"]').length >0){
						default_text  = el.vars.this_list_option.find('button[name="'+el.vars.this_form.val()+'"]').eq(0).html().split('<span>')[0];
						el.vars.this_list_option.find('button[name="'+el.vars.this_form.val()+'"]').eq(0).parent('li').addClass(el.options.selectedClass);
					}else{
						default_text = "선택";
					}
				}else{
					if(el.vars.this_list.find("."+el.options.selectedClass).length){
						$selected_index = el.vars.this_list_option.index(el.vars.this_list.find(el.options.selectEl+"."+el.options.selectedClass));
						var default_text = el.vars.this_list_option_e.eq($selected_index).html();
					}
				}

				if(default_text=="") default_text = el.vars.this_headline.text();

				//$list.addClass("hidden");

				if(el.options.headlineDefault){
					el.vars.this_headline.empty().append(el.options.headlineDefault);
				}else{
					el.vars.this_headline.empty().append(default_text);
				}

				var maxWidthValue = 0;
				el.vars.this_list_option_e.each(function(){
					if($(this).outerWidth(true) > maxWidthValue) maxWidthValue = $(this).outerWidth(true);
				});
				el.css("min-width",maxWidthValue+20);
				el.vars.this_list.addClass('hide');

				if(el.options.focusFlag) el.vars.this_headline.focus();

				//기본 이벤트설정
				el.vars.this_headline.unbind();
				el.vars.this_headline
					.on("click",function(event){
						event.stopPropagation();
						event.preventDefault();
						if(el.hasClass(el.options.onClass)){ methods.conHide(); }
						else{ methods.conShow();}
					})
					.on("focus",function(){el.addClass(el.options.focusClass);})
					.on("blur",function(){el.removeClass(el.options.focusClass);});

				$(document).on('click', function() {
					if(el.hasClass(el.options.onClass)){ methods.conHide(); }
				});

				//$list.css("min-width",el.options.listWidth+"px");
				if($.browser.className=="msie7"){ el.vars.this_list_option_e.css("width", el.options.listWidth-(el.vars.this_list_option_e.outerWidth()-el.vars.this_list_option_e.width())); }

				//옵션이벤트설정
				el.vars.this_list_option_e.unbind();
				el.vars.this_list_option_e
					.on("click",function(event){
						el.vars.this_list_option.removeClass(el.options.selectedClass);
						$(this).parent().addClass(el.options.selectedClass);

						if(el.options.selectType=="form"){
							el.vars.this_headline.empty().append($(this).html());
							if(el.vars.this_form.val() != $(this).attr("name")){
								el.vars.this_form.val($(this).attr("name"));
								el.vars.this_form.attr("title",$(this).html().split(/<span>/i)[0]);
								el.vars.this_form.trigger("change");
							}
						}else{
							if($(this).attr('href').indexOf('#none') == -1 && $(this).attr("target")!="_blank"){
								//event.preventDefault();
								el.vars.this_headline.empty().append($(this).html());
							}else{
								//el.vars.this_headline.empty().append($(this).html());
								return true;
							}
						}

						//selectClose();
						if(typeof el.options.callBack === 'function') {
							return el.options.callBack.call(this);
						}
					})
					.on("focus mouseover",function(){
						el.addClass(el.options.focusClass);
						$(this).parent().addClass("focus");
					})
					.on("blur mouseout",function(){
						el.removeClass(el.options.focusClass);
						$(this).parent().removeClass("focus");
					});
			};

			/* ---------------------------------------------------------------------------
				selectlist.initReload : 이벤트 재설정
			--------------------------------------------------------------------------- */
			el.reloadOutput = function(){
				el.css("min-width","");
				methods.initEvent();
				//el.vars.this_form.val("");
				//el.vars.this_headline.html("선택");
			};
			el.closeOutput = function(){
				methods.conHide();
			};
			/* ---------------------------------------------------------------------------
				selectlist.conShow : 열기
			--------------------------------------------------------------------------- */
			methods.conShow = function(){

				$("."+el.options.onClass).removeClass(el.options.onClass);
				selectlists.each(function(index){
					if(selectlists[index]!=el){
						selectlists[index].closeOutput();
					}
				});
				el.addClass(el.options.onClass);
				//$cont.parents(".wrap").addClass("wrap-on");
				el.vars.this_list.removeClass("hide");
				//selectUlPos();
			};
			/* ---------------------------------------------------------------------------
				selectlist.conHide : 컨텐츠닫기
			--------------------------------------------------------------------------- */
			methods.conHide = function(){

				el.removeClass(el.options.onClass);
				el.vars.this_list.addClass("hide");
				el.vars.this_list_option_e.removeClass('active');
				//$cont.parents(".wrap").removeClass("wrap-on");
				//el.vars.this_headline.focus();
			};

			methods.init();

			selectlists = $(document).data(pluginName);

			if (!selectlists){
				selectlists = $([]);
			}

			if ($.inArray(el, selectlists) === -1){
				selectlists.push(el);
			}
			$(document).data(pluginName, selectlists);
			el.data(pluginName, el);
			return el;
		}
	});
})(window, jQuery);