#include "order_book.hpp"

#include <gtest/gtest.h>

using namespace singularity::exchange;

TEST(OrderBookGTest, MainTenEventsAndTotals) {
    OrderBook book;
    std::vector<std::string> got;
    auto push = [&](const std::vector<BookEvent>& evs) {
        ASSERT_TRUE(book.verify_invariants());
        for (const auto& ev : evs) {
            got.push_back(format_guide02_event(ev));
        }
    };

    push(book.submit_order({OrderType::Limit, "A", Side::Sell, 102, 4}));
    push(book.submit_order({OrderType::Limit, "B", Side::Sell, 101, 3}));
    push(book.submit_order({OrderType::Limit, "C", Side::Sell, 101, 5}));
    push(book.submit_order({OrderType::Limit, "D", Side::Buy, 99, 6}));
    push(book.submit_order({OrderType::Limit, "E", Side::Buy, 102, 6}));
    push(book.cancel_order("C"));
    push(book.submit_order({OrderType::Market, "F", Side::Buy, 0, 6}));
    push(book.submit_order({OrderType::Limit, "G", Side::Buy, 99, 2}));
    push(book.submit_order({OrderType::Limit, "H", Side::Sell, 98, 7}));
    push(book.cancel_order("D"));

    for (const auto& ord : book.open_orders_in_arrival_order()) {
        got.push_back(format_guide02_open(ord));
    }

    std::vector<std::string> expected = {
        "REST A 102 4",   "REST B 101 3",  "REST C 101 5", "REST D 99 6",
        "FILL E B 101 3", "FILL E C 101 3","CANCEL C 2",   "FILL F A 102 4",
        "EXPIRE F 2",     "REST G 99 2",   "FILL H D 99 6","FILL H G 99 1",
        "REJECT D",       "OPEN G B 99 1",
    };
    EXPECT_EQ(got, expected);
}

TEST(OrderBookGTest, MiddleCancelPreservesFifo) {
    OrderBook book;
    book.submit_order({OrderType::Limit, "Z", Side::Sell, 100, 3});
    book.submit_order({OrderType::Limit, "M", Side::Sell, 100, 2});
    book.submit_order({OrderType::Limit, "A", Side::Sell, 100, 4});

    auto cancel_ev = book.cancel_order("M");
    ASSERT_EQ(cancel_ev.size(), 1u);
    EXPECT_EQ(format_guide02_event(cancel_ev[0]), "CANCEL M 2");

    auto fills = book.submit_order({OrderType::Market, "C", Side::Buy, 0, 5});
    ASSERT_EQ(fills.size(), 2u);
    EXPECT_EQ(format_guide02_event(fills[0]), "FILL C Z 100 3");
    EXPECT_EQ(format_guide02_event(fills[1]), "FILL C A 100 2");
    EXPECT_TRUE(book.verify_invariants());
}

TEST(OrderBookGTest, RejectsDuplicateIdAndValidatesBadInputs) {
    OrderBook book;
    book.submit_order({OrderType::Limit, "K", Side::Buy, 95, 4});
    EXPECT_EQ(format_guide02_event(book.cancel_order("K")[0]), "CANCEL K 4");
    EXPECT_EQ(format_guide02_event(book.cancel_order("K")[0]), "REJECT K");
    EXPECT_EQ(format_guide02_event(book.submit_order({OrderType::Limit, "K", Side::Sell, 98, 5})[0]), "REJECT K");
    EXPECT_THROW(book.submit_order({OrderType::Limit, "BAD", Side::Buy, 0, 5}), std::invalid_argument);
    EXPECT_THROW(book.submit_order({OrderType::Limit, "BAD2", Side::Buy, 100, -1}), std::invalid_argument);
}
