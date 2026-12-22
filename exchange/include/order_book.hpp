#pragma once

#include <cstdint>
#include <functional>
#include <list>
#include <map>
#include <optional>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace singularity::exchange {

enum class Side {
    Buy,
    Sell
};

enum class OrderType {
    Limit,
    Market
};

struct OrderRequest {
    OrderType type;
    std::string id;
    Side side;
    int64_t price_ticks;  // Must be > 0 for Limit; ignored (0) for Market.
    int64_t quantity;     // Must be > 0.
};

struct RestingOrder {
    std::string id;
    Side side;
    int64_t price_ticks;
    int64_t remaining_qty;
    uint64_t arrival_seq;
};

struct TradeFill {
    std::string incoming_id;
    std::string resting_id;
    int64_t price_ticks;
    int64_t quantity;
    Side aggressor_side;
};

enum class BookEventType {
    Rest,
    Fill,
    Expire,
    Cancel,
    Reject
};

struct BookEvent {
    BookEventType type;
    std::string order_id;
    std::string counter_id;
    Side side;
    int64_t price_ticks;
    int64_t quantity;
};

struct PriceLevelSummary {
    int64_t price_ticks;
    int64_t total_qty;
    size_t order_count;
};

struct BookSnapshot {
    std::optional<int64_t> best_bid;
    std::optional<int64_t> best_ask;
    std::optional<int64_t> spread;
    std::optional<double> mid_price;
    std::vector<PriceLevelSummary> bids;
    std::vector<PriceLevelSummary> asks;
    std::vector<RestingOrder> open_orders;  // Ordered by arrival_seq ascending.
};

class OrderBook {
public:
    OrderBook() = default;

    std::vector<BookEvent> submit_order(const OrderRequest& req);
    std::vector<BookEvent> cancel_order(const std::string& order_id);

    std::optional<int64_t> best_bid() const;
    std::optional<int64_t> best_ask() const;
    std::optional<int64_t> spread() const;
    std::optional<double> mid_price() const;
    int64_t depth_at(Side side, int64_t price_ticks) const;

    std::vector<RestingOrder> open_orders_in_arrival_order() const;
    BookSnapshot snapshot() const;
    const std::vector<TradeFill>& trades() const { return trades_; }

    // Verifies core Guide 02 & exchange invariants after any operation.
    bool verify_invariants() const;

private:
    struct OrderLocator {
        Side side;
        int64_t price_ticks;
        std::list<RestingOrder>::iterator iter;
    };

    using BidBook = std::map<int64_t, std::list<RestingOrder>, std::greater<int64_t>>;
    using AskBook = std::map<int64_t, std::list<RestingOrder>>;

    BidBook bids_;
    AskBook asks_;
    std::unordered_map<std::string, OrderLocator> index_;
    std::unordered_set<std::string> seen_ids_;
    std::vector<TradeFill> trades_;
    uint64_t next_seq_ = 1;

    template <typename OppositeBook>
    void match_against_book(
        const OrderRequest& req,
        int64_t& remaining,
        OppositeBook& opp_book,
        std::vector<BookEvent>& events);
};

std::string format_guide02_event(const BookEvent& ev);
std::string format_guide02_open(const RestingOrder& ord);

}  // namespace singularity::exchange
