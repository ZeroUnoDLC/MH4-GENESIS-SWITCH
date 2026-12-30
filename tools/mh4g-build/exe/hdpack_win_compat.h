// The texture converter's Windows build only: what the runtime's tree takes from other C libraries and the pinned llvm-mingw
// does not have (std::aligned_alloc) or no longer pulls in by itself (<cstdlib>, <exception>). It is passed with -include, so
// the tree itself stays byte for byte the pinned one.
#pragma once
#include <cstdlib>
#include <exception>
#include <malloc.h>
namespace std { using ::_aligned_malloc; }
#define aligned_alloc(alignment, bytes) _aligned_malloc((bytes), (alignment))
