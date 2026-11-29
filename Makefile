.PHONY: benchmark check

benchmark:
	python app/benchmark.py --mode $(or $(MODE),gpu) $(ARGS)

check:
	python -m unittest discover -s tests
