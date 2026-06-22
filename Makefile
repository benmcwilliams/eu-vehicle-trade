.PHONY: data figures validate analysis

export MPLCONFIGDIR := $(CURDIR)/.cache/matplotlib

data:
	python3 src/download_trade_data.py

figures:
	python3 scripts/plot_partner_matrix.py
	python3 scripts/plot_country_matrix.py
	python3 scripts/plot_trade_totals.py
	python3 scripts/plot_year_comparison.py

validate:
	python3 scripts/validate_data.py

analysis:
	python3 scripts/analyze_partners.py
