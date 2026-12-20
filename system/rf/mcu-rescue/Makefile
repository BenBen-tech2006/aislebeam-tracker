CC ?= gcc
CFLAGS ?= -std=c99 -Wall -Wextra -Werror -O2

all: test_rescue

rescue_table.h: ../../../data/rescue/rescue.json gen_rescue_table.py
	python gen_rescue_table.py

test_rescue: rescue_core.c test_rescue.c rescue_core.h rescue_hal.h rescue_table.h
	$(CC) $(CFLAGS) rescue_core.c test_rescue.c -lm -o test_rescue

test: test_rescue
	./test_rescue

clean:
	rm -f test_rescue test_rescue.exe
