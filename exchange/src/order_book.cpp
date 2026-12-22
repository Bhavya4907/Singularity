#include "order_book.hpp"

#include <algorithm>
#include <stdexcept>

namespace singularity::exchange {

namespace {

bool price_crosses(Side incoming_side, OrderType type, int64_t limit_price, int64_t resting_price) {
    if (type == OrderType::Market) {
        return true;
    }
    if (incoming_side == Side::Buy) {
        return resting_price <= limit_price;
    }
    return resting_price >= limit_price;
}

}  // namespace

template <typename OppositeBook>
void OrderBook::match_against_book(
    const OrderRequest& req,
    int64_t& remaining,
    OppositeBook& opp_book,
    std::vector<BookEvent>& events) {
    while (remaining > 0 && !opp_book.empty()) {
        auto level_it = opp_book.begin();
        int64_t resting_price = level_it->first;
        if (!price_crosses(req.side, req.type, req.price_ticks, resting_price)) {
            break;
        }

        auto& queue = level_it->second;
        while (remaining > 0 && !queue.empty()) {
            RestingOrder& resting = queue.front();
            int64_t fill_qty = std::min(remaining, resting.remaining_qty);

            remaining -= fill_qty;
            resting.remaining_qty -= fill_qty;

            events.push_back(BookEvent{
                BookEventType::Fill,
                req.id,
                resting.id,
                req.side,
                resting_price,
                fill_qty,
            });
            trades_.push_back(TradeFill{
                req.id,
                resting.id,
                resting_price,
                fill_qty,
                req.side,
            });

            if (resting.remaining_qty == 0) {
                index_.erase(resting.id);
                queue.pop_front();
            }
        }

        if (queue.empty()) {
            opp_book.erase(level_it);
        }
    }
}

std::vector<BookEvent> OrderBook::submit_order(const OrderRequest& req) {
    if (req.id.empty()) {
        throw std::invalid_argument("Order ID must not be empty");
    }
    if (req.quantity <= 0) {
        throw std::invalid_argument("Order quantity must be positive");
    }
    if (req.type == OrderType::Limit && req.price_ticks <= 0) {
        throw std::invalid_argument("Limit order price_ticks must be positive");
    }

    std::vector<BookEvent> events;
    if (seen_ids_.count(req.id) != 0) {
        events.push_back(BookEvent{
            BookEventType::Reject,
            req.id,
            "",
            req.side,
            0,
            0,
        });
        return events;
    }
    seen_ids_.insert(req.id);

    int64_t remaining = req.quantity;
    if (req.side == Side::Buy) {
        match_against_book(req, remaining, asks_, events);
    } else {
        match_against_book(req, remaining, bids_, events);
    }

    if (remaining > 0) {
        if (req.type == OrderType::Limit) {
            uint64_t seq = next_seq_++;
            RestingOrder resting{req.id, req.side, req.price_ticks, remaining, seq};
            if (req.side == Side::Buy) {
                auto& queue = bids_[req.price_ticks];
                queue.push_back(resting);
                auto it = std::prev(queue.end());
                index_[req.id] = OrderLocator{Side::Buy, req.price_ticks, it};
            } else {
                auto& queue = asks_[req.price_ticks];
                queue.push_back(resting);
                auto it = std::prev(queue.end());
                index_[req.id] = OrderLocator{Side::Sell, req.price_ticks, it};
            }
            events.push_back(BookEvent{
                BookEventType::Rest,
                req.id,
                "",
                req.side,
                req.price_ticks,
                remaining,
            });
        } else {
            events.push_back(BookEvent{
                BookEventType::Expire,
                req.id,
                "",
                req.side,
                0,
                remaining,
            });
        }
    }

    return events;
}

std::vector<BookEvent> OrderBook::cancel_order(const std::string& order_id) {
    std::vector<BookEvent> events;
    auto found = index_.find(order_id);
    if (found == index_.end()) {
        events.push_back(BookEvent{
            BookEventType::Reject,
            order_id,
            "",
            Side::Buy,
            0,
            0,
        });
        return events;
    }

    OrderLocator loc = found->second;
    int64_t cancelled_qty = loc.iter->remaining_qty;
    int64_t price = loc.price_ticks;
    Side side = loc.side;

    if (side == Side::Buy) {
        auto level_it = bids_.find(price);
        level_it->second.erase(loc.iter);
        if (level_it->second.empty()) {
            bids_.erase(level_it);
        }
    } else {
        auto level_it = asks_.find(price);
        level_it->second.erase(loc.iter);
        if (level_it->second.empty()) {
            asks_.erase(level_it);
        }
    }
    index_.erase(found);

    events.push_back(BookEvent{
        BookEventType::Cancel,
        order_id,
        "",
        side,
        price,
        cancelled_qty,
    });
    return events;
}

std::optional<int64_t> OrderBook::best_bid() const {
    if (bids_.empty()) {
        return std::nullopt;
    }
    return bids_.begin()->first;
}

std::optional<int64_t> OrderBook::best_ask() const {
    if (asks_.empty()) {
        return std::nullopt;
    }
    return asks_.begin()->first;
}

std::optional<int64_t> OrderBook::spread() const {
    if (bids_.empty() || asks_.empty()) {
        return std::nullopt;
    }
    return asks_.begin()->first - bids_.begin()->first;
}

std::optional<double> OrderBook::mid_price() const {
    if (bids_.empty() || asks_.empty()) {
        return std::nullopt;
    }
    return 0.5 * (static_cast<double>(asks_.begin()->first) +
                  static_cast<double>(bids_.begin()->first));
}

int64_t OrderBook::depth_at(Side side, int64_t price_ticks) const {
    int64_t total = 0;
    if (side == Side::Buy) {
        auto it = bids_.find(price_ticks);
        if (it != bids_.end()) {
            for (const auto& ord : it->second) {
                total += ord.remaining_qty;
            }
        }
    } else {
        auto it = asks_.find(price_ticks);
        if (it != asks_.end()) {
            for (const auto& ord : it->second) {
                total += ord.remaining_qty;
            }
        }
    }
    return total;
}

std::vector<RestingOrder> OrderBook::open_orders_in_arrival_order() const {
    std::vector<RestingOrder> result;
    result.reserve(index_.size());
    for (const auto& [_, loc] : index_) {
        result.push_back(*loc.iter);
    }
    std::sort(result.begin(), result.end(),
              [](const RestingOrder& a, const RestingOrder& b) {
                  return a.arrival_seq < b.arrival_seq;
              });
    return result;
}

BookSnapshot OrderBook::snapshot() const {
    BookSnapshot snap;
    snap.best_bid = best_bid();
    snap.best_ask = best_ask();
    snap.spread = spread();
    snap.mid_price = mid_price();

    for (const auto& [price, queue] : bids_) {
        int64_t qty = 0;
        for (const auto& ord : queue) {
            qty += ord.remaining_qty;
        }
        snap.bids.push_back(PriceLevelSummary{price, qty, queue.size()});
    }
    for (const auto& [price, queue] : asks_) {
        int64_t qty = 0;
        for (const auto& ord : queue) {
            qty += ord.remaining_qty;
        }
        snap.asks.push_back(PriceLevelSummary{price, qty, queue.size()});
    }
    snap.open_orders = open_orders_in_arrival_order();
    return snap;
}

bool OrderBook::verify_invariants() const {
    if (!bids_.empty() && !asks_.empty()) {
        if (bids_.begin()->first >= asks_.begin()->first) {
            return false;
        }
    }
    std::unordered_set<std::string> active_ids;
    for (const auto& [price, queue] : bids_) {
        if (queue.empty()) {
            return false;
        }
        for (const auto& ord : queue) {
            if (ord.remaining_qty <= 0 || ord.price_ticks != price || ord.side != Side::Buy) {
                return false;
            }
            if (!active_ids.insert(ord.id).second) {
                return false;
            }
        }
    }
    for (const auto& [price, queue] : asks_) {
        if (queue.empty()) {
            return false;
        }
        for (const auto& ord : queue) {
            if (ord.remaining_qty <= 0 || ord.price_ticks != price || ord.side != Side::Sell) {
                return false;
            }
            if (!active_ids.insert(ord.id).second) {
                return false;
            }
        }
    }
    return active_ids.size() == index_.size();
}

std::string format_guide02_event(const BookEvent& ev) {
    switch (ev.type) {
        case BookEventType::Rest:
            return "REST " + ev.order_id + " " + std::to_string(ev.price_ticks) + " " +
                   std::to_string(ev.quantity);
        case BookEventType::Fill:
            return "FILL " + ev.order_id + " " + ev.counter_id + " " +
                   std::to_string(ev.price_ticks) + " " + std::to_string(ev.quantity);
        case BookEventType::Expire:
            return "EXPIRE " + ev.order_id + " " + std::to_string(ev.quantity);
        case BookEventType::Cancel:
            return "CANCEL " + ev.order_id + " " + std::to_string(ev.quantity);
        case BookEventType::Reject:
            return "REJECT " + ev.order_id;
    }
    return "";
}

std::string format_guide02_open(const RestingOrder& ord) {
    char side_ch = (ord.side == Side::Buy) ? 'B' : 'S';
    return "OPEN " + ord.id + " " + side_ch + " " + std::to_string(ord.price_ticks) + " " +
           std::to_string(ord.remaining_qty);
}

}  // namespace singularity::exchange
