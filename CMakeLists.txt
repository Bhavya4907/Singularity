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

# Phase 1: Cross-platform Week 1 accounting reference binary
add_executable(week1_backtest_cpp research/backtester/cpp/backtest.cpp)

# Phase 3: C++17 Limit Order Book & Matching Engine library
add_library(singularity_exchange STATIC exchange/src/order_book.cpp)
target_include_directories(singularity_exchange PUBLIC exchange/include)

add_executable(guide02_orderbook_cpp exchange/src/guide02_cli.cpp)
target_link_libraries(guide02_orderbook_cpp PRIVATE singularity_exchange)

add_executable(test_order_book_cpp exchange/tests/test_order_book.cpp)
target_link_libraries(test_order_book_cpp PRIVATE singularity_exchange)

enable_testing()
add_test(NAME OrderBookStandaloneTests COMMAND test_order_book_cpp)

# Optional GoogleTest target (enabled on CI or when GTest is installed)
option(ENABLE_GTEST "Build GoogleTest suite for exchange/" OFF)
if(ENABLE_GTEST)
    find_package(GTest CONFIG QUIET)
    if(NOT GTest_FOUND)
        include(FetchContent)
        FetchContent_Declare(
            googletest
            URL https://github.com/google/googletest/archive/refs/tags/v1.14.0.zip
        )
        set(gtest_force_shared_crt ON CACHE BOOL "" FORCE)
        FetchContent_MakeAvailable(googletest)
    endif()
    add_executable(exchange_gtest exchange/tests/test_order_book_gtest.cpp)
    target_link_libraries(exchange_gtest PRIVATE singularity_exchange GTest::gtest_main)
    include(GoogleTest)
    gtest_discover_tests(exchange_gtest)
endif()
