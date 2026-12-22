#include "order_book.hpp"

#include <cctype>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using singularity::exchange::BookEvent;
using singularity::exchange::OrderBook;
using singularity::exchange::OrderRequest;
using singularity::exchange::OrderType;
using singularity::exchange::Side;

int64_t parse_strict_i64(const std::string& token) {
    if (token.empty()) {
        throw std::invalid_argument("Empty integer token");
    }
    size_t pos = 0;
    int64_t val = std::stoll(token, &pos);
    if (pos != token.size()) {
        throw std::invalid_argument("Invalid integer token: " + token);
    }
    return val;
}

std::vector<std::string> split_ws(const std::string& line) {
    std::istringstream iss(line);
    std::vector<std::string> tokens;
    std::string tok;
    while (iss >> tok) {
        tokens.push_back(tok);
    }
    return tokens;
}

Side parse_side(const std::string& tok) {
    if (tok == "B") return Side::Buy;
    if (tok == "S") return Side::Sell;
    throw std::invalid_argument("Bad side: " + tok);
}

}  // namespace

int main(int argc, char* argv[]) {
    std::string path = "orders.txt";
    for (int i = 1; i < argc; ++i) {
        std::string arg = argv[i];
        if (arg == "--orders" && i + 1 < argc) {
            path = argv[++i];
        } else {
            std::cerr << "Unknown argument: " << arg << "\n";
            return 1;
        }
    }

    std::ifstream file(path);
    if (!file) {
        std::cerr << "Missing orders.txt\n";
        return 1;
    }

    OrderBook book;
    std::string line;
    try {
        while (std::getline(file, line)) {
            if (!line.empty() && line.back() == '\r') {
                line.pop_back();
            }
            std::vector<std::string> tokens = split_ws(line);
            if (tokens.empty()) {
                continue;
            }

            const std::string& kind = tokens[0];
            std::vector<BookEvent> events;
            if (kind == "L" || kind == "M") {
                if (tokens.size() != 5) {
                    throw std::invalid_argument("Bad row");
                }
                OrderType type = (kind == "L") ? OrderType::Limit : OrderType::Market;
                const std::string& id = tokens[1];
                Side side = parse_side(tokens[2]);
                int64_t price = parse_strict_i64(tokens[3]);
                int64_t qty = parse_strict_i64(tokens[4]);
                if (type == OrderType::Market && price != 0) {
                    throw std::invalid_argument("Market order price placeholder must be 0");
                }
                events = book.submit_order(OrderRequest{type, id, side, price, qty});
            } else if (kind == "X") {
                if (tokens.size() != 2) {
                    throw std::invalid_argument("Bad row");
                }
                events = book.cancel_order(tokens[1]);
            } else {
                throw std::invalid_argument("Bad row");
            }

            for (const auto& ev : events) {
                std::cout << singularity::exchange::format_guide02_event(ev) << "\n";
            }
            if (!book.verify_invariants()) {
                std::cerr << "OrderBook invariant violation\n";
                return 2;
            }
        }

        for (const auto& ord : book.open_orders_in_arrival_order()) {
            std::cout << singularity::exchange::format_guide02_open(ord) << "\n";
        }
    } catch (const std::exception& err) {
        std::cerr << "Bad row: " << err.what() << "\n";
        return 1;
    }

    return 0;
}
