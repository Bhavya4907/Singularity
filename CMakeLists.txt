cmake_minimum_required(VERSION 3.16)
project(SingularityExchange LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

if(MSVC)
    add_compile_options(/W4 /WX)
else()
    add_compile_options(-Wall -Wextra -Wpedantic -Werror)
endif()

# Phase 1: Cross-platform Week 1 accounting reference binary (preserved for parity checks)
add_executable(week1_backtest_cpp research/backtester/cpp/backtest.cpp)

# Phase 3 placeholder: Limit Order Book & Matching Engine will be added under exchange/
# option(BUILD_EXCHANGE_TESTS "Build GoogleTest suite for exchange/" ON)
