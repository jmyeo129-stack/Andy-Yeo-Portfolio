# 법령용어 번역 도우미 (로컬 앱)

패러리걸팀 번역가를 위해 제작된 로컬 데스크톱 앱입니다. 국가법령정보센터의
법령용어 API를 조회한 뒤, DeepL 번역 결과에 용어 치환/하이라이트를 적용합니다.

## 주요 기능

- 법령용어 API(JSON) 조회 및 용어 목록 구축
- DeepL API 문장 단위 번역
- 용어 하이라이트 및 번역문 치환
- 텍스트 번역 / 파일 번역 (페이지 분리)

## 실행 환경

- Python 3.11+ (Tkinter 포함)

## 실행 방법

```bash
python app.py
```

## 설정 방법

앱 실행 후 메인 화면의 **API 설정** 섹션에 아래 값을 입력하고 저장하세요.
설정은 프로젝트 루트의 `config.json`에 저장됩니다.

- 법령용어 API URL
- 법령용어 API 키
- 법령용어 API 키 파라미터 (기본값: serviceKey)
- 법령용어 API 추가 파라미터 (예: returnType=json&numOfRows=10)
- DeepL API URL (기본값: https://api-free.deepl.com/v2/translate)
- DeepL API 키

### 법령용어 API URL 형식

아래 중 하나를 사용하세요.

1) 기본 쿼리 파라미터 방식

```
https://example.com/law-term/search
```

2) 템플릿 방식

```
https://example.com/law-term/search?query={query}&serviceKey={apiKey}
```

## 사용 흐름

1) 메인 화면에서 **텍스트 번역** 또는 **파일 번역**을 선택합니다.
2) 용어 검색어를 입력하고 법령용어 API에서 용어를 불러옵니다.
3) 번역할 텍스트 또는 파일을 입력한 뒤 DeepL 번역을 실행합니다.
4) 번역 결과에 용어 치환과 하이라이트가 적용됩니다.

## 출력 파일

파일 번역 결과는 원본 파일과 같은 위치에
`*_translated.txt` 형식으로 저장됩니다.
