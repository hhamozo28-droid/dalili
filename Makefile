.PHONY: help e2e-live install install-dev install-desktop run test lint fmt build-desktop check-live mobile-install mobile-sync mobile-android clean

help:            ## عرض الأوامر المتاحة
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-18s\033[0m %s\n", $$1, $$2}'

install:         ## تثبيت متطلبات التشغيل
	pip install -r requirements.txt

install-dev:     ## تثبيت متطلبات التشغيل + الاختبار + ruff
	pip install -r requirements.txt -r requirements-dev.txt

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
	ruff format app tests scripts desktop.py

build-desktop:   ## تجميع الملف التنفيذي (dist/dalili أو dist/dalili.exe)
	python scripts/build_desktop.py

check-live:      ## فحص رابط منشور: make check-live URL=https://<project>.vercel.app
	python scripts/check_live.py "$(URL)"

e2e-live:        ## اختبار سيناريو الأستاذ كاملاً على الرابط الحيّ: make e2e-live URL=https://<project>.vercel.app
	python scripts/e2e_live.py "$(URL)" --code "$(or $(CODE),hamozo28)" $(if $(KEEP),--keep,)

mobile-install:  ## تثبيت أدوات تغليف الهاتف (Capacitor)
	cd mobile && npm install

mobile-sync:     ## مزامنة تغليف الهاتف بعد تغيير الإعداد
	cd mobile && npx cap sync

mobile-android:  ## إضافة منصّة Android (مرّة واحدة) ثم فتح Android Studio
	cd mobile && npx cap add android && npx cap open android

clean:           ## حذف مخلفات البناء والاختبار
	rm -rf build dist .pytest_cache .ruff_cache htmlcov .coverage
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
