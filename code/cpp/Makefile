CXX      ?= clang++
CXXFLAGS ?= -std=c++20 -O2 -Wall -Wextra -Wpedantic -Werror -pthread -I.

TESTS := $(patsubst %.cpp,build/%,$(wildcard test_*.cpp))

.PHONY: test sanitize clean
test: $(TESTS)
	@for t in $(TESTS); do echo "== $$t"; ./$$t || exit 1; done

build/%: %.cpp $(wildcard *.hpp)
	@mkdir -p build
	$(CXX) $(CXXFLAGS) $< -o $@

# The same tests under ThreadSanitizer (data races), then AddressSanitizer + UndefinedBehaviorSanitizer.
sanitize:
	@mkdir -p build
	@for t in $(basename $(wildcard test_*.cpp)); do \
	  echo "== $$t (thread)"; \
	  $(CXX) -std=c++20 -O1 -g -fsanitize=thread -pthread -I. $$t.cpp -o build/tsan_$$t && ./build/tsan_$$t || exit 1; \
	  echo "== $$t (address, undefined)"; \
	  $(CXX) -std=c++20 -O1 -g -fsanitize=address,undefined -pthread -I. $$t.cpp -o build/asan_$$t && ./build/asan_$$t || exit 1; \
	done

clean:
	rm -rf build
