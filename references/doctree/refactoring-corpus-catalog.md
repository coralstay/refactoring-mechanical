---
title: doctree-refactoring-corpus-catalog
description: freeride(doctree)에서 추출한 리팩토링·테스트·아키텍처·다언어·데이터베이스 검증 서지 100권 및 공개 표준·오픈소스 색인
authors: [coralstay, ai-antigravity]
license: AGPL-3.0-only
status: draft
created_date: '2026-12-20'
updated_date: '2026-12-20'
---

# 독트리(`freeride`) 리팩토링 정본 자료 카탈로그

<!-- [왜] refactoring-mechanical의 27종 기계적 리팩토링 전략과 0단계 preflight 준비도 기준이 근거하는 원서 서지·국제 표준·검증 논문·오픈소스 도구를 독트리(freeride) 원천에서 직접 추출해 단일 참조 색인으로 보관한다. -->
<!-- [동작] freeride/doctree/docs/VERIFIED_LIBRARY_CATALOG.md(5대 공학 분야 100권), freeride/references/drive-staging(테스트·스타일·아키텍처 공개 표준 16종), freeride/references/registry.yaml(DB 리팩토링 표준·도구)을 저작권 안전 메타데이터 형식으로 요약한다. -->
<!-- [확인] source-header lint --strict 및 docsync check --strict 실행으로 형식과 정합성을 검증한다. -->
<!-- [한계] 저작권 보호를 위해 원서 PDF 본문은 포함하지 않으며, 공개 가능한 서지 식별자(ISBN-13/DOI)와 공식 표준 포인터만 수록한다. -->

- **추출 원천**: `freeride/doctree/docs/VERIFIED_LIBRARY_CATALOG.md` (5대 공학 분야 **100권**), `freeride/references/registry.yaml`, `freeride/references/drive-staging/`
- **핵심 리팩토링 원칙**: 모든 리팩토링은 **외부 관측 행위(observable behavior)와 정보 의미론을 보존하면서 내부 구조만 개선**하는 변환에 한정하며, 테스트·실측 기준선(0단계 `preflight`)과 사후 게이트(`verify`)로 비회귀를 증명한다.

## 1. 독트리 공개 테스트·스타일·아키텍처 표준 (`freeride/references/drive-staging/`)

| 분류 | 표준 · 학술 논문 · 가이드 | 독트리 보관 경로 / 식별자 | `refactoring-mechanical` 적용 영역 |
| :--- | :--- | :--- | :--- |
| **변이 테스트** | Papadakis et al. (2019), *Mutation Testing Advances* | `02-testing-standards/Papadakis-et-al-2019-Mutation-Testing-Advances.pdf` (`DOI 10.1016/bs.adcom.2018.03.015`) | `preflight` (`L3_INSTRUMENTED` 변이 축), `SAFE-04` |
| **메타모픽 테스트** | Chen et al. (2018), *Metamorphic Testing Survey* | `02-testing-standards/Chen-et-al-2018-Metamorphic-Testing-Survey.pdf` (`DOI 10.1145/3143561`) | 오라클 부재 구간 행위 보존 검증 |
| **차분 테스트** | McKeeman / DiffSpec (2024), *Differential Testing* | `02-testing-standards/DiffSpec-2024-Differential-Testing-arXiv-2410.04249.pdf` (`arXiv:2410.04249`) | 리팩토링 전·후 입출력 동등성 대조 (`verify`) |
| **속성·상태 테스트** | Claessen & Hughes (2000), *QuickCheck* · Hypothesis Stateful | `02-testing-standards/Claessen-Hughes-2000-QuickCheck.pdf`, `hypothesis-rule-based-stateful-testing.html` | `preflight` (`property-based` 계층) |
| **조합 테스트 · SSDF** | NIST SP 800-142 · NIST SP 800-218 SSDF v1.1 | `02-testing-standards/NIST-SP-800-142-*.pdf`, `NIST-SP-800-218-SSDF-v1.1.pdf` | 보안·조합 입력 경계 검증 |
| **아키텍처 · 피트니스** | Martin Fowler *Architecture Guide* · *Practical Test Pyramid* · Thoughtworks *Architectural Fitness Functions* | `05-architecture-oop-design/*.html` | `preflight` 5축 설계, `arch-fitness` (`FF-01`~`FF-08`), `STR-03` |
| **언어 스타일 규격** | PEP 8 · PEP 257 · PEP 484 · PEP 517 · Google Python/Shell Style Guides | `04-python-shell-style/*` | `HYG-01`~`HYG-03`, `STR-09` |
| **데이터베이스 리팩토링** | Ambler & Sadalage *Refactoring Databases* (`ISBN 9780321293534`) · Fowler *Parallel Change* · PostgreSQL/MySQL Online DDL | [`database-table-refactoring.md`](database-table-refactoring.md) · [`rdb-refactoring-case-studies.md`](rdb-refactoring-case-studies.md) | `SAFE-03`, `DB-01`~`DB-04` |

## 2. 독트리 검증 서지 — 소프트웨어 설계·품질 (35권)

| # | 세부분야 | 카탈로그명 — 정식 서명 (저자 · 출판사) | 식별자 (`ISBN-13` / 판본) |
| :-: | :--- | :--- | :--- |
| 039 | 클린 코드·리팩터링 | Code Complete 2 — Code Complete 코드 컴플리트 2 (Second Edition · 전자책) *(스티브 맥코넬 (Steve McConnell), 박찬규 역 · 위키북스)* | `9791158394035` |
| 040 | 클린 코드·리팩터링 | 굳코드 배드코드 — 좋은 코드, 나쁜 코드 *(톰 롱, Tom Long)* | `9791191600896` |
| 041 | 클린 코드·리팩터링 | 더 나은 프로그래머 되는법 — 더 나은 프로그래머 되는 법 *(피트 구들리프)* | `9791169212335` |
| 042 | 클린 코드·리팩터링 | 레거시코드활용전략 — 레거시 코드 활용 전략 *(마이클 C. 페더스, Michael Feathers)* | `9791161752075` |
| 043 | 클린 코드·리팩터링 | 리팩터링 2판 — 리팩터링 2판 (리팩토링 개정판) *(마틴 파울러, Martin Fowler)* | `9791162242742` |
| 044 | 클린 코드·리팩터링 | 실용주의 프로그래머 — 실용주의 프로그래머 20주년 기념판 *(데이비드 토머스, David Thomas)* | `9788966263363` |
| 045 | 클린 코드·리팩터링 | 읽기 쉬운 코드 — 읽기 쉬운 코드 (Code That Fits in Your Head · 전자책) *(마크 시먼 (Mark Seemann), 김현규 역 · 길벗)* | `9791140709274` |
| 046 | 클린 코드·리팩터링 | 자바로 배우는 리팩토링 입문 — 자바로 배우는 리팩토링 입문 *(유키 히로시, 結城 浩)* | `9791160502855` |
| 047 | 클린 코드·리팩터링 | 켄트 벡의 Tidy First — 켄트 벡의 Tidy First? (전자책) *(켄트 벡 (Kent Beck), 안영회 역 · 한빛미디어)* | `9791169218139` |
| 048 | 클린 코드·리팩터링 | 클린 소프트웨어 — 클린 소프트웨어 *(로버트 C. 마틴, Robert C. Martin)* | `9791185890852` |
| 049 | 클린 코드·리팩터링 | 패턴을 활용한 리팩토링 — 패턴을 활용한 리팩터링 (신판) *(조슈아 케리에브스키 (Joshua Kerievsky), 윤성준·조상민 역 · 인사이트)* | `9788991268920` |
| 050 | 객체지향·디자인 패턴·DDD | Design Patterns in Java — X.Y. Wang — Design Patterns in Java: Interview Questions and Answers (전자책 전용) *(X.Y. Wang · Digital / KDP Series)* | `Leanpub / KDP Digital Series` |
| 051 | 객체지향·디자인 패턴·DDD | 도메인 주도 개발 시작하기 — 도메인 주도 개발 시작하기 *(최범균)* | `9791162245385` |
| 052 | 객체지향·디자인 패턴·DDD | 디자인 패턴의 아름다움 — 디자인 패턴의 아름다움 (전자책) *(왕정 (王爭), 김진호 역 · 제이펍)* | `9791192987521` |
| 053 | 객체지향·디자인 패턴·DDD | 만들면서 배우는 클린아키텍처 — 만들면서 배우는 클린 아키텍처 *(톰 홈버그, Tom Hombergs)* | `9791158392758` |
| 054 | 객체지향·디자인 패턴·DDD | 서비스 디자인 패턴 — 서비스 디자인 패턴 *(로버트 다이뇨)* | `9788960774797` |
| 055 | 객체지향·디자인 패턴·DDD | 엔터프라이즈 애플리케이션 아키텍처 패턴 — 엔터프라이즈 애플리케이션 아키텍처 패턴 *(마틴 파울러, Martin Fowler)* | `9791158390174` |
| 056 | 객체지향·디자인 패턴·DDD | 오브젝트 — 오브젝트 *(조영호)* | `9791158391409` |
| 057 | 객체지향·디자인 패턴·DDD | 자바 언어로 배우는 디자앤패턴 — Java 언어로 배우는 디자인 패턴 입문 *(유키 히로시, 結城 浩)* | `9788931467505` |
| 058 | 소프트웨어 아키텍처·대규모 시스템 | Design Patterns for Cloud Native Application — 클라우드 네이티브 애플리케이션 디자인 패턴 (전자책) *(카순 인드라시리, 스리스칸다라자 수호타얀 · 한빛미디어)* | `9791169216029` |
| 059 | 소프트웨어 아키텍처·대규모 시스템 | Fundermentals of Software Architecture — 소프트웨어 아키텍처 101 (Fundamentals of Software Architecture · 전자책) *(마크 리처즈 (Mark Richards), 닐 포드 (Neal Ford), 이일웅 역 · 한빛미디어)* | `9791162246450` |
| 060 | 소프트웨어 아키텍처·대규모 시스템 | The Art Of Scalability — The Art of Scalability (2nd Edition) *(Martin L. Abbott, Michael T. Fisher · Addison-Wesley Professional)* | `9780134032801` |
| 061 | 소프트웨어 아키텍처·대규모 시스템 | restful api — RESTful Web API *(레오나르드 리처드슨, Sam Ruby)* | `9788966261635` |
| 062 | 소프트웨어 아키텍처·대규모 시스템 | 데이터 중심 어플리케이션 설계 — 데이터 중심 애플리케이션 설계 *(마틴 클레프만, Martin Kleppmann)* | `9791158390983` |
| 063 | 소프트웨어 아키텍처·대규모 시스템 | 모던 API 아키텍처 설계 전략 — 모던 API 아키텍처 설계 전략 (전자책) *(제임스 고프, 대니얼 브라이언트, 매튜 어번 · 책만)* | `9791124309001` |
| 064 | 소프트웨어 아키텍처·대규모 시스템 | 소프트웨어 아키텍처 The Hard Parts — 소프트웨어 아키텍처 The Hard Parts (전자책) *(닐 포드, 마크 리처즈, 프라모드 사달라지, 자막 데그하니 · 한빛미디어)* | `9791169216203` |
| 065 | 소프트웨어 아키텍처·대규모 시스템 | 웹 개발자를 위한 대규모 서비스를 지탱하는 기술 — 대규모 서비스를 지탱하는 기술 *(다나카 신지)* | `9788994506128` |
| 066 | 소프트웨어 아키텍처·대규모 시스템 | 웹 앱 api 개발을 위한 그래프큐엘 — 웹 앱 API 개발을 위한 GraphQL *(이브 포셀로, Eve Porcello)* | `9788966262533` |
| 067 | 테스트 | Apache Jmenter 오픈소스로 대용량 웹 서비스 성능 테스트하기 — Apache JMeter : 오픈소스로 대용량 웹 서비스 성능 테스트하기 (Hanbit eBook Realtime 84) *(장재만 · 한빛미디어)* | `9788968487231` |
| 068 | 테스트 | Junit In Action 3th — JUnit in Action 3판 : TDD를 위한 테스트 원칙, 도구 및 활용 (전자책) *(커털린 투도세 (Cătălin Tudose), 이동준 역 · 인사이트)* | `9788966264483` |
| 069 | 테스트 | 유닛 테스팅 단위 테스트 — 단위 테스트 *(블라디미르 코리코프, Vladimir Khorikov)* | `9791161755748` |
| 070 | 테스트 | 자바와 Junit을 활용한 실용주의 단위 테스트 — 자바와 JUnit을 활용한 실용주의 단위 테스트 *(제프 랭어, 앤디 헌트, 데이브 토마스 · 길벗)* | `9791160508383` |
| 071 | 테스트 | 테스트 주도 개발 — 테스트 주도 개발 (Test-Driven Development: By Example) *(켄트 벡 (Kent Beck), 김창준·강규영 역 · 인사이트)* | `9788966261024` |
| 072 | 프로젝트 관리 | PMBOK 8th — A Guide to the Project Management Body of Knowledge (PMBOK® Guide, 8th Edition) *(Project Management Institute · PMI)* | `9781628258295` |
| 073 | 프로젝트 관리 | 맨먼스미신 — 맨먼스 미신 *(프레더릭 브룩스, Frederick P. Brooks, Jr.)* | `9788966261321` |

## 3. 독트리 검증 서지 — 프로그래밍 언어 (21권)

| # | 세부분야 | 카탈로그명 — 정식 서명 (저자 · 출판사) | 식별자 (`ISBN-13` / 판본) |
| :-: | :--- | :--- | :--- |
| 018 | Java·JVM | JAVA CONCURRENCY IN PRACTICE — Java Concurrency in Practice *(Brian Goetz, Tim Peierls, Joshua Bloch, Joseph Bowbeer, David Holmes, Doug Lea · Addison-Wesley)* | `9780321349606` |
| 019 | Java·JVM | JVM 밑바닥까지 파헤치기 — JVM 밑바닥까지 파헤치기 (전자책) *(저우즈밍 (周志明), 이복연 역 · 인사이트)* | `9788966264476` |
| 020 | Java·JVM | Trouble shooting java — 트러블슈팅 자바 (Troubleshooting Java · 전자책) *(라우렌치우 스필커 (Laurentiu Spilca), 이일웅 역 · 제이펍)* | `9791193926376` |
| 021 | Java·JVM | 모던 자바 동시성 프로그래밍 — 모던 자바 동시성 프로그래밍 (전자책) *(A. N. M. 바즐루어 라만, 오명운 역 · 책만)* | `9791124309049` |
| 022 | Java·JVM | 모던 자바 인 액션 — 모던 자바 인 액션 *(라울-게이브리얼 우르마, Alan Mycroft)* | `9791162242025` |
| 023 | Java·JVM | 이펙티브 자바 3편 — 이펙티브 자바 *(조슈아 블로크, Joshua Bloch)* | `9788966262281` |
| 024 | Kotlin | Atomic Kotlin — Atomic Kotlin *(Bruce Eckel, Svetlana Isakova · MindView LLC)* | `9780981872551` |
| 025 | Kotlin | 이펙티브 코틀린 — 이펙티브 코틀린 (Effective Kotlin) *(마르친 모스칼라 (Marcin Moskała), 윤인성 역 · 인사이트)* | `9788966263370` |
| 026 | C·C++ | A Tour of C++ — A Tour of C++ (2nd Edition 한국어판) *(비야네 스트롭스트룹 (Bjarne Stroustrup), 최광민 역 · 에이콘출판)* | `9791161752679` |
| 027 | C·C++ | C++ STL 프로그래밍 — C++17 STL 프로그래밍 : C++17 표준 라이브러리를 활용하는 90가지 레시피 *(야체크 갈로비치 (Jacek Galowicz), 권혁이·오은진 역 · 에이콘출판)* | `9791161753119` |
| 028 | C·C++ | 고성능을위한씨피피 — 고성능을 위한 언어 C++ *(빅터 세르, Viktor Sehr)* | `9791161753911` |
| 029 | C·C++ | 실무자를 위한 C언어 100제 — 실무자를 위한 C 언어 100제 *(강병익)* | `9788956749242` |
| 030 | C·C++ | 전문가를 위한 C — 전문가를 위한 C *(캄란 아미니, Kamran Amini)* | `9791169210348` |
| 031 | C·C++ | 전문가를 위한 C++ — 전문가를 위한 C++ (개정4판) *(마크 그레고리 (Marc Gregoire), 남기혁 역 · 한빛미디어)* | `9791162242087` |
| 032 | C·C++ | 초보자를 위한 C언어 300제 — 초보자를 위한 C 언어 300제 *(김은철)* | `9788956747330` |
| 033 | Python | flunt python — 전문가를 위한 파이썬 *(루시아누 하말류, Luciano Ramalho)* | `9791169211772` |
| 034 | Python | 초보자를 위한 파이썬 200제 — 초보자를 위한 파이썬(Python) 200제 (초판) *(장삼용 · 정보문화사)* | `9788956747347` |
| 035 | JavaScript·TypeScript | 모던 자바 스크립트 — 모던 자바스크립트 Deep Dive : 자바스크립트의 기본 개념과 동작 원리 *(이웅모 · 위키북스)* | `9791158392239` |
| 036 | JavaScript·TypeScript | 이펙티브 타입스크립트 — 이펙티브 타입스크립트 (Effective TypeScript 1판) *(댄 밴더캄 (Dan VanderKam), 장원호 역 · 인사이트)* | `9788966263134` |
| 037 | JavaScript·TypeScript | 코어 자바스크립트 — 코어 자바스크립트 *(정재남)* | `9791158391720` |
| 038 | JavaScript·TypeScript | 타입스크립트 React Nextjs 로 배우는 실전 웹 애플리케이션 개발 — 타입스크립트, 리액트, Next.js로 배우는 실전 웹 애플리케이션 개발 (전자책) *(테지마 타쿠야, 요시다 타케토, 타카바야시 요시키 · 위키북스)* | `9791158394738` |

## 4. 독트리 검증 서지 — 웹·백엔드 프레임워크 (12권)

| # | 세부분야 | 카탈로그명 — 정식 서명 (저자 · 출판사) | 식별자 (`ISBN-13` / 판본) |
| :-: | :--- | :--- | :--- |
| 074 | Spring·JPA | Java Persistence with Spring Data and Hibernate — Java Persistence with Spring Data and Hibernate *(Cătălin Tudose · Manning Publications)* | `9781617299186` |
| 075 | Spring·JPA | Persistence Best Practice for Java Application — Persistence Best Practices for Java Applications (1st Edition) *(Otávio Santana, Karina Varela · Packt Publishing)* | `9781837631278` |
| 076 | Spring·JPA | 스프링 5 레시피 2 — 스프링 5 레시피 (4판) — 2권 (10장~) *(마틴 데니엄, 다니엘 루비오, 조시 롱, 이일웅 역 · 한빛미디어)* | `9791162241035` |
| 077 | Spring·JPA | 스프링 5레시피 1 — 스프링 5 레시피 (4판) — 1권 (1~9장) *(마틴 데니엄, 다니엘 루비오, 조시 롱, 이일웅 역 · 한빛미디어)* | `9791162241035` |
| 078 | Spring·JPA | 스프링으로 하는 마이크로서비스 구축 — 스프링으로 하는 마이크로서비스 구축 (1판) *(매그너스 라슨 (Magnus Larsson), 박규태 역 · 에이콘출판)* | `9791161754673` |
| 079 | Spring·JPA | 전문가를위한 스프링 5 — 전문가를 위한 스프링 5 *(율리아나 코스미나)* | `9791160508864` |
| 080 | Spring·JPA | 짧고 굵게 배우는 JSP 웹 프로그래밍과 스프링 프레임워크 — 짧고 굵게 배우는 JSP 웹 프로그래밍과 스프링 프레임워크 (전자책 · 5쇄 반영) *(황희정 · 한빛아카데미)* | `9791156648024` |
| 081 | Spring·JPA | 토비의 스프링 1 — 토비의 스프링 3.1 Vol. 1 : 스프링의 이해와 원리 *(이일민 · 에이콘출판)* | `9788960773417` |
| 082 | Spring·JPA | 토비의 스프링 2 — 토비의 스프링 3.1 Vol. 2 : 스프링의 기술과 선택 *(이일민 · 에이콘출판)* | `9788960773424` |
| 083 | Java 웹(JSP/서블릿) | 성낙현의 JSP 자바 웹 프로그래밍 2판 — 성낙현의 JSP 자바 웹 프로그래밍 (2판 · 전자책) *(성낙현 · 골든래빗)* | `9791191905328` |
| 084 | Java 웹(JSP/서블릿) | 자바 웹 개발 워크북 — 자바 웹 개발 워크북 *(구멍가게 코딩단)* | `9788965403340` |
| 085 | Java 웹(JSP/서블릿) | 자바 웹 프로그래밍 Next Step — 자바 웹 프로그래밍 Next Step *(박재성)* | `9788997924240` |

## 5. 독트리 검증 서지 — 데이터베이스 (18권)

| # | 세부분야 | 카탈로그명 — 정식 서명 (저자 · 출판사) | 식별자 (`ISBN-13` / 판본) |
| :-: | :--- | :--- | :--- |
| 086 | SQL 활용 | sql cookbook — SQL 쿡북 *(앤서니 몰리나로, Anthony Molinaro)* | `9791162245125` |
| 087 | SQL 활용 | sql안티패턴 — SQL AntiPatterns : 개발자가 알아야 할 25가지 SQL 함정과 해법 *(빌 카윈 (Bill Karwin), 윤성준 역 · 인사이트)* | `9788966260041` |
| 088 | SQL 활용 | 데이터 분석을 위한 SQL 레시피 — 데이터 분석을 위한 SQL 레시피 (전자책 · 4쇄 반영) *(가사키 나가토, 다미야 나오토, 윤인성 역 · 한빛미디어)* | `9791162249673` |
| 089 | SQL 활용 | 러닝sql — 러닝 SQL *(앨런 볼리외, Alan Beaulieu)* | `9791162244074` |
| 090 | SQL 활용 | 실용 SQL — 실용 SQL *(앤서니 드바로스, Anthony Debarros)* | `9788931465952` |
| 091 | SQL 튜닝·Oracle | 오라클 성능 고도화 원리와 해법 1 0 — 오라클 성능 고도화 원리와 해법 1 *(조시형)* | `9791191941043` |
| 092 | SQL 튜닝·Oracle | 오라클 성능 고도화 원리와 해법 1 1 — 오라클 성능 고도화 원리와 해법 1 (분책 2) *(조시형 · 디비안(DBian))* | `9791191941043` |
| 093 | SQL 튜닝·Oracle | 오라클 성능 고도화 원리와 해법 2 0 — 오라클 성능 고도화 원리와 해법 2 *(조시형)* | `9791191941050` |
| 094 | SQL 튜닝·Oracle | 오라클 성능 고도화 원리와 해법 2 1 — 오라클 성능 고도화 원리와 해법 2 (분책 2) *(조시형 · 디비안(DBian))* | `9791191941050` |
| 095 | SQL 튜닝·Oracle | 오라클 성능 고도화 원리와 해법 2 2 — 오라클 성능 고도화 원리와 해법 2 (분책 3) *(조시형 · 디비안(DBian))* | `9791191941050` |
| 096 | SQL 튜닝·Oracle | 친절한 SQL 튜닝 — 친절한 SQL 튜닝 : 개발자를 위한 SQL 튜닝 입문서 *(조시형 · 디비안(DBian))* | `9791196395704` |
| 097 | MySQL·MongoDB | mysql8.0 1 — Real MySQL 8.0 1권 *(백은빈)* | `9791158392703` |
| 098 | MySQL·MongoDB | mysql8.0 2 — Real MySQL 8.0 2권 *(백은빈)* | `9791158392727` |
| 099 | MySQL·MongoDB | real mongoDB — Real Mongo DB *(이성욱)* | `9791158390921` |
| 100 | SQL 자격증(SQLP·SQLD) | SQL 개발자 기출문제 핵심 500제 — 이기적 SQL 개발자 기출문제 핵심 500제 *(-)* | `9788931469165` |
| 101 | SQL 자격증(SQLP·SQLD) | sqlp1 — 국가공인 SQLP 자격검정 핵심노트 I *(조시형 · 디비안(DBian))* | `9791191941005` |
| 102 | SQL 자격증(SQLP·SQLD) | sqlp2 — 국가공인 SQLP 자격검정 핵심노트 II *(조시형 · 디비안(DBian))* | `9791191941012` |
| 103 | SQL 자격증(SQLP·SQLD) | sql전문가가이드 — SQL 전문가 가이드 *(한국데이터산업진흥원)* | `9788988474860` |

## 6. 독트리 검증 서지 — 인프라·DevOps·클라우드 (14권)

| # | 세부분야 | 카탈로그명 — 정식 서명 (저자 · 출판사) | 식별자 (`ISBN-13` / 판본) |
| :-: | :--- | :--- | :--- |
| 104 | 컨테이너·클라우드 | Cloud Native — 클라우드 네이티브 (Cloud Native · 전자책) *(보리스 숄, 트렌트 스완슨, 피터 야우쇼베츠 · 한빛미디어)* | `9791162247846` |
| 105 | 컨테이너·클라우드 | Docker Deep Dive — Docker Deep Dive (June 2023 Edition) *(Nigel Poulton · Packt / Poulton)* | `9781916585256` |
| 106 | 컨테이너·클라우드 | The Kubernetes book 2023 Edition — The Kubernetes Book (January 2023 Edition) *(Nigel Poulton · Packt / Poulton)* | `9781916585003` |
| 107 | 컨테이너·클라우드 | aws 비용 최적화 — AWS 비용 최적화 바이블 *(엘리 만수르, Eli Mansoor)* | `9791169210058` |
| 108 | 컨테이너·클라우드 | 배워서 바로 쓰는 aws 14가지 패턴 — 배워서 바로 쓰는 14가지 AWS 구축 패턴 *(가와카미 아키히사, 川上明久)* | `9791162242841` |
| 109 | DevOps·관찰 가능성·신뢰성 | Building Secuire And Reliable System — SRE를 위한 시스템 설계와 구축 (Building Secure & Reliable Systems · 전자책) *(헤더 애드킨스 외 5인, 장현희 역 · 한빛미디어)* | `9791162246337` |
| 110 | DevOps·관찰 가능성·신뢰성 | 데브옵스 엔지니어를 위한 실전 관찰 가능성 엔지니어링 — 데브옵스 엔지니어를 위한 실전 관찰 가능성 엔지니어링 (전자책) *(채리티 메이저, 리즈 퐁 존스, 조지 미란다 · 한빛미디어)* | `9791169218245` |
| 111 | DevOps·관찰 가능성·신뢰성 | 이펙티브 데브옵스 2nd — AWS를 통한 효과적인 데브옵스 구축 2/e (Effective DevOps with AWS, 2nd Ed.) *(요게쉬 라헤자, 주세페 보르게세, 나다니엘 펠슨 · 에이콘출판)* | `9791161754536` |
| 112 | DevOps·관찰 가능성·신뢰성 | 프로메테우스 오픈소스 모니터링 시스템 — 프로메테우스, 오픈소스 모니터링 시스템 (전자책) *(브라이언 브라질 (Brian Brazil) · 책만)* | `9791189909086` |
| 113 | Linux·개발 도구(Vim·Git) | Adventures with the Linux Command Line — Adventures with the Linux Command Line (First Internet Edition) *(William Shotts · LinuxCommand.org)* | `CC BY-NC-ND 3.0 US (First Internet Edition)` |
| 114 | Linux·개발 도구(Vim·Git) | Efficient Linux at the Command Line — 효율적인 리눅스 명령어 사용의 기술 *(대니얼 J. 바렛, Daniel J. Barrett)* | `9791140707454` |
| 115 | Linux·개발 도구(Vim·Git) | Git Ry — Ryan Hodson — Ry's Git Tutorial 전자책 에디션 *(Ryan Hodson)* | `RyPress Digital eBook (ASIN B009F7M8TC)` |
| 116 | Linux·개발 도구(Vim·Git) | Practical Vim Second Edition — Practical Vim: Edit Text at the Speed of Thought (2nd Edition) *(Drew Neil · The Pragmatic Bookshelf)* | `9781680501278` |
| 117 | Linux·개발 도구(Vim·Git) | Pro GIt 공식문서Pdf로 대체할것 — Pro Git (Second Edition) *(Scott Chacon, Ben Straub · Apress)* | `9781484200773` |
