py_init:
	rm -rf .pyenv/
	python3 -m venv ./.pyenv
	./.pyenv/bin/pip install --upgrade pip
	./.pyenv/bin/pip install -r pkt.txt

.PHONY:py_init


