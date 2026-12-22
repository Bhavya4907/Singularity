#include "order_book.hpp"

#include <cassert>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

using namespace singularity::exchange;

namespace {

std::vector<std::string> run_lines(const std::vector<OrderRequest>& orders,
                                   const std::vector<std::string>& cancels,
                                   const std::vector<bool>& is_cancel) {
    OrderBook book;
    std::vector<std::string> out;
    size_t o_idx = 0;
    size_t c_idx = 0;
    for (bool cancel : is_cancel) {
        std::vector<BookEvent> evs =
            cancel ? book.cancel_order(cancels[c_idx++]) : book.submit_order(orders[o_idx++]);
        assert(book.verify_invariants());
        for (const auto& ev : evs) {
            out.push_back(format_guide02_event(ev));
        }
    }
    for (const auto& ord : book.open_orders_in_arrival_order()) {
        out.push_back(format_guide02_open(ord));
    }
    return out;
}

void test_main_ten_events() {
    OrderBook book;
    std::vector<std::string> got;
    auto push = [&](const std::vector<BookEvent>& evs) {
        assert(book.verify_invariants());
        for (const auto& ev : evs) {
            got.push_back(format_guide02_event(ev));
        }
    };

    push(book.submit_order({OrderType::Limit, "A", Side::Sell, 102, 4}));
    push(book.submit_order({OrderType::Limit, "B", Side::Sell, 101, 3}));
    push(book.submit_order({OrderType::Limit, "C", Side::Sell, 101, 5}));
    push(book.submit_order({OrderType::Limit, "D", Side::Buy, 99, 6}));

    assert(book.best_ask() == 101);
    assert(book.best_bid() == 99);
    assert(book.spread() == 2);
    assert(book.mid_price() == 100.0);
    assert(book.depth_at(Side::Sell, 101) == 8);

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
        "REST A 102 4",
        "REST B 101 3",
        "REST C 101 5",
        "REST D 99 6",
        "FILL E B 101 3",
        "FILL E C 101 3",
        "CANCEL C 2",
        "FILL F A 102 4",
        "EXPIRE F 2",
        "REST G 99 2",
        "FILL H D 99 6",
        "FILL H G 99 1",
        "REJECT D",
        "OPEN G B 99 1",
    };
    assert(got == expected);
}

void test_middle_queue_cancel_preserves_fifo() {
    OrderBook book;
    book.submit_order({OrderType::Limit, "O1", Side::Sell, 100, 2});
    book.submit_order({OrderType::Limit, "O2", Side::Sell, 100, 3});
    book.submit_order({OrderType::Limit, "O3", Side::Sell, 100, 4});

    auto cancel_ev = book.cancel_order("O2");
    assert(cancel_ev.size() == 1 && format_guide02_event(cancel_ev[0]) == "CANCEL O2 3");
    assert(book.depth_at(Side::Sell, 100) == 6);

    auto fill_ev = book.submit_order({OrderType::Market, "M1", Side::Buy, 0, 5});
    assert(fill_ev.size() == 2);
    assert(format_guide02_event(fill_ev[0]) == "FILL M1 O1 100 2");
    assert(format_guide02_event(fill_ev[1]) == "FILL M1 O3 100 3");
    assert(book.verify_invariants());
}

void test_rejects_invalid_and_reused_ids() {
    OrderBook book;
    book.submit_order({OrderType::Limit, "K", Side::Buy, 95, 4});
    auto c1 = book.cancel_order("K");
    auto c2 = book.cancel_order("K");
    auto reuse = book.submit_order({OrderType::Limit, "K", Side::Sell, 98, 5});
    assert(format_guide02_event(c1[0]) == "CANCEL K 4");
    assert(format_guide02_event(c2[0]) == "REJECT K");
    assert(format_guide02_event(reuse[0]) == "REJECT K");

    bool threw = false;
    try {
        book.submit_order({OrderType::Limit, "BAD", Side::Buy, 100, 0});
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    if (!threw) {
        throw std::runtime_error("submit_order accepted an invalid zero quantity");
    }
    (void)run_lines;
}

}  // namespace

int main() {
    test_main_ten_events();
    test_middle_queue_cancel_preserves_fifo();
    test_rejects_invalid_and_reused_ids();
    std::cout << "All C++ OrderBook unit tests passed.\n";
    return 0;
}
