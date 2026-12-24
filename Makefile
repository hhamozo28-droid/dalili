.PHONY: help install install-dev install-desktop run test lint fmt build-desktop clean

help:            ## عرض الأوامر المتاحة
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install:         ## تثبيت متطلبات التشغيل
	pip install -r requirements.txt

install-dev:     ## تثبيت متطلبات التشغيل + الاختبار + ruff
	pip install -r requirements.txt -r requirements-dev.txt
	pip install ruff

install-desktop: ## تثبيت متطلبات تطبيق الحاسوب (pywebview + pyinstaller)
	pip install -r requirements-desktop.txt

run:             ## تشغيل الخادم المحلي على http://localhost:8000
	python run.py

test:            ## تشغيل الاختبارات (بدون إنترنت / بدون AI)
	FREE_AI_ENABLED=0 pytest -q

lint:            ## فحص الكود بـ ruff
	ruff check .

fmt:             ## إصلاح تنسيق الكود بـ ruff
	ruff check --fix .
	ruff format .

build-desktop:   ## تجميع الملف التنفيذي (dist/dalili أو dist/dalili.exe)
	python scripts/build_desktop.py

clean:           ## حذف مخلفات البناء والاختبار
	rm -rf build dist .pytest_cache .ruff_cache htmlcov .coverage
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
