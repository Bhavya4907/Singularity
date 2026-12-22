// Five-day single-stock backtester for Genesis 2.0 Singularity Week 1.

#include <algorithm>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

constexpr int kExpectedDays = 5;

struct PriceBar {
    std::string date_str;
    double open_price;
    double close_price;
};

struct StrategyConfig {
    double starting_cash = 10000.0;
    int buy_day = 1;
    int sell_day = 4;
    int shares_per_trade = 4;
    double fee_rate = 0.001;
};

struct DailyRecord {
    std::string date_str;
    int trade;
    int shares;
    double fee;
    double cash;
    double equity;
    std::optional<double> simple_return_pct;
    std::optional<double> log_return_pct;
};

std::string trim(const std::string& input) {
    size_t start = 0;
    while (start < input.size() && std::isspace(static_cast<unsigned char>(input[start]))) {
        ++start;
    }
    size_t end = input.size();
    while (end > start && std::isspace(static_cast<unsigned char>(input[end - 1]))) {
        --end;
    }
    return input.substr(start, end - start);
}

std::string strip_utf8_bom(const std::string& line) {
    if (line.size() >= 3 &&
        static_cast<unsigned char>(line[0]) == 0xEF &&
        static_cast<unsigned char>(line[1]) == 0xBB &&
        static_cast<unsigned char>(line[2]) == 0xBF) {
        return line.substr(3);
    }
    return line;
}

std::string to_lower_ascii(std::string text) {
    for (char& ch : text) {
        ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    }
    return text;
}

std::vector<std::string> split_csv_line(const std::string& line) {
    std::vector<std::string> fields;
    std::stringstream ss(line);
    std::string item;
    while (std::getline(ss, item, ',')) {
        fields.push_back(item);
    }
    if (!line.empty() && line.back() == ',') {
        fields.push_back("");
    }
    return fields;
}

bool is_leap_year(int year) {
    return (year % 4 == 0 && year % 100 != 0) || (year % 400 == 0);
}

void validate_iso_date(const std::string& date_str) {
    if (date_str.size() != 10 || date_str[4] != '-' || date_str[7] != '-') {
        throw std::runtime_error("Invalid date format '" + date_str + "': expected YYYY-MM-DD");
    }
    for (size_t i = 0; i < date_str.size(); ++i) {
        if (i == 4 || i == 7) {
            continue;
        }
        if (!std::isdigit(static_cast<unsigned char>(date_str[i]))) {
            throw std::runtime_error("Invalid date format '" + date_str + "': expected YYYY-MM-DD");
        }
    }

    int year = std::stoi(date_str.substr(0, 4));
    int month = std::stoi(date_str.substr(5, 2));
    int day = std::stoi(date_str.substr(8, 2));
    if (month < 1 || month > 12) {
        throw std::runtime_error("Invalid calendar date '" + date_str + "'");
    }

    static constexpr int kDaysInMonth[] = {31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31};
    int max_day = kDaysInMonth[month - 1];
    if (month == 2 && is_leap_year(year)) {
        max_day = 29;
    }
    if (day < 1 || day > max_day) {
        throw std::runtime_error("Invalid calendar date '" + date_str + "'");
    }
}

double parse_positive_price(const std::string& raw, const std::string& day_label) {
    std::string cleaned = trim(raw);
    if (cleaned.empty() || cleaned.find(',') != std::string::npos ||
        cleaned.find('x') != std::string::npos || cleaned.find('X') != std::string::npos) {
        throw std::runtime_error("Bad price on " + day_label);
    }
    size_t consumed = 0;
    double value = 0.0;
    try {
        value = std::stod(cleaned, &consumed);
    } catch (const std::exception&) {
        throw std::runtime_error("Bad price on " + day_label);
    }
    if (consumed != cleaned.size() || !std::isfinite(value) || value <= 0.0) {
        throw std::runtime_error("Bad price on " + day_label);
    }
    return value;
}

int parse_strict_int(const std::string& raw, const std::string& flag) {
    std::string cleaned = trim(raw);
    if (cleaned.empty()) {
        throw std::runtime_error("Invalid integer for " + flag + ": '" + raw + "'");
    }
    size_t consumed = 0;
    int value = 0;
    try {
        value = std::stoi(cleaned, &consumed);
    } catch (const std::exception&) {
        throw std::runtime_error("Invalid integer for " + flag + ": '" + raw + "'");
    }
    if (consumed != cleaned.size()) {
        throw std::runtime_error("Invalid integer for " + flag + ": '" + raw + "'");
    }
    return value;
}

double parse_strict_double(const std::string& raw, const std::string& flag) {
    std::string cleaned = trim(raw);
    if (cleaned.empty()) {
        throw std::runtime_error("Invalid number for " + flag + ": '" + raw + "'");
    }
    size_t consumed = 0;
    double value = 0.0;
    try {
        value = std::stod(cleaned, &consumed);
    } catch (const std::exception&) {
        throw std::runtime_error("Invalid number for " + flag + ": '" + raw + "'");
    }
    if (consumed != cleaned.size()) {
        throw std::runtime_error("Invalid number for " + flag + ": '" + raw + "'");
    }
    return value;
}

std::vector<PriceBar> load_prices(const std::string& path) {
    std::ifstream file(path);
    if (!file) {
        throw std::runtime_error("Missing price file: " + path);
    }

    std::string header_line;
    if (!std::getline(file, header_line)) {
        throw std::runtime_error("Price file is empty");
    }
    if (!header_line.empty() && header_line.back() == '\r') {
        header_line.pop_back();
    }
    header_line = strip_utf8_bom(header_line);
    std::vector<std::string> header = split_csv_line(header_line);
    if (header.size() != 3 ||
        to_lower_ascii(trim(header[0])) != "date" ||
        to_lower_ascii(trim(header[1])) != "open" ||
        to_lower_ascii(trim(header[2])) != "close") {
        throw std::runtime_error("Invalid CSV header: expected date,open,close");
    }

    std::vector<PriceBar> bars;
    std::set<std::string> seen_dates;
    std::string previous_date;
    std::string line;
    int line_number = 1;

    while (std::getline(file, line)) {
        ++line_number;
        if (!line.empty() && line.back() == '\r') {
            line.pop_back();
        }
        if (trim(line).empty()) {
            throw std::runtime_error("Blank row on CSV line " + std::to_string(line_number));
        }

        std::vector<std::string> fields = split_csv_line(line);
        if (fields.size() != 3) {
            throw std::runtime_error(
                "Malformed row on CSV line " + std::to_string(line_number) +
                ": expected 3 columns, got " + std::to_string(fields.size()));
        }

        std::string date_str = trim(fields[0]);
        validate_iso_date(date_str);

        if (seen_dates.count(date_str) != 0) {
            throw std::runtime_error("Duplicate date detected: " + date_str);
        }
        // YYYY-MM-DD lexicographical order matches chronological order once format is validated.
        if (!previous_date.empty() && date_str <= previous_date) {
            throw std::runtime_error(
                "Dates must be strictly oldest-first: " + date_str + " follows " + previous_date);
        }

        double open_price = parse_positive_price(fields[1], date_str);
        double close_price = parse_positive_price(fields[2], date_str);

        seen_dates.insert(date_str);
        previous_date = date_str;
        bars.push_back(PriceBar{date_str, open_price, close_price});
    }

    if (static_cast<int>(bars.size()) != kExpectedDays) {
        throw std::runtime_error(
            "Expected exactly " + std::to_string(kExpectedDays) +
            " trading days, got " + std::to_string(bars.size()));
    }
    return bars;
}

void validate_strategy(const StrategyConfig& config) {
    if (!std::isfinite(config.starting_cash) || config.starting_cash <= 0.0) {
        throw std::runtime_error("Starting cash must be positive and finite");
    }
    if (!std::isfinite(config.fee_rate) || config.fee_rate < 0.0) {
        throw std::runtime_error("Fee rate must be non-negative and finite");
    }
    if (config.shares_per_trade <= 0) {
        throw std::runtime_error("Shares per trade must be positive");
    }
    if (config.buy_day < 1 || config.buy_day >= config.sell_day || config.sell_day > kExpectedDays) {
        throw std::runtime_error(
            "Invalid trade days: must satisfy 1 <= buy_day < sell_day <= " +
            std::to_string(kExpectedDays));
    }
}

std::string format_two_decimals(double value) {
    if (std::abs(value) < 1e-12) {
        value = 0.0;
    }
    std::ostringstream out;
    out << std::fixed << std::setprecision(2) << value;
    return out.str();
}

std::vector<DailyRecord> run_backtest(const std::vector<PriceBar>& bars, const StrategyConfig& config) {
    validate_strategy(config);

    double cash = config.starting_cash;
    int shares = 0;
    std::optional<double> previous_close;
    std::vector<DailyRecord> records;
    records.reserve(bars.size());

    for (size_t idx = 0; idx < bars.size(); ++idx) {
        int day_index = static_cast<int>(idx) + 1;
        const PriceBar& bar = bars[idx];

        // Reset trade every day so prior orders never leak forward.
        int trade = 0;
        if (day_index == config.buy_day) {
            trade = config.shares_per_trade;
        } else if (day_index == config.sell_day) {
            trade = -config.shares_per_trade;
        }

        double fee = std::abs(trade) * bar.open_price * config.fee_rate;
        double cash_delta = static_cast<double>(trade) * bar.open_price + fee;

        if (trade > 0 && cash - cash_delta < -1e-9) {
            throw std::runtime_error(
                "Insufficient cash on " + bar.date_str + ": need " +
                format_two_decimals(cash_delta) + ", have " + format_two_decimals(cash));
        }
        if (shares + trade < 0) {
            throw std::runtime_error(
                "Cannot sell " + std::to_string(-trade) + " shares on " + bar.date_str +
                ": only hold " + std::to_string(shares));
        }

        cash -= cash_delta;
        if (std::abs(cash) < 1e-12) {
            cash = 0.0;
        }
        shares += trade;
        double equity = cash + static_cast<double>(shares) * bar.close_price;

        std::optional<double> simple_pct;
        std::optional<double> log_pct;
        if (previous_close.has_value()) {
            double ratio = bar.close_price / *previous_close;
            simple_pct = 100.0 * (ratio - 1.0);
            log_pct = 100.0 * std::log(ratio);
        }

        records.push_back(DailyRecord{
            bar.date_str,
            trade,
            shares,
            fee,
            cash,
            equity,
            simple_pct,
            log_pct,
        });
        previous_close = bar.close_price;
    }

    return records;
}

void print_summary(
    const std::vector<PriceBar>& bars,
    const std::vector<DailyRecord>& records,
    const StrategyConfig& config) {
    double buy_open = bars[static_cast<size_t>(config.buy_day - 1)].open_price;
    double sell_open = bars[static_cast<size_t>(config.sell_day - 1)].open_price;
    double n = static_cast<double>(config.shares_per_trade);
    double formula_equity =
        config.starting_cash + n * (sell_open - buy_open) - config.fee_rate * n * (buy_open + sell_open);

    double total_fees = 0.0;
    for (const auto& rec : records) {
        total_fees += rec.fee;
    }

    size_t best_stock_idx = 1;
    for (size_t i = 2; i < records.size(); ++i) {
        if (std::abs(*records[i].simple_return_pct) > std::abs(*records[best_stock_idx].simple_return_pct)) {
            best_stock_idx = i;
        }
    }

    size_t best_acct_idx = 0;
    double best_acct_abs = -1.0;
    double best_acct_delta = 0.0;
    double best_acct_pct = 0.0;
    for (size_t i = 0; i < records.size(); ++i) {
        double prev_equity = (i == 0) ? config.starting_cash : records[i - 1].equity;
        double delta = records[i].equity - prev_equity;
        if (std::abs(delta) > best_acct_abs) {
            best_acct_abs = std::abs(delta);
            best_acct_idx = i;
            best_acct_delta = delta;
            best_acct_pct = 100.0 * (records[i].equity / prev_equity - 1.0);
        }
    }

    double stock_pct = *records[best_stock_idx].simple_return_pct;

    std::cerr << "--- Summary ---\n";
    std::cerr << "Formula final equity: " << format_two_decimals(formula_equity)
              << " | Program final equity: " << format_two_decimals(records.back().equity) << "\n";
    std::cerr << "Stock biggest daily move: " << records[best_stock_idx].date_str << " ("
              << (stock_pct >= 0.0 ? "+" : "") << format_two_decimals(stock_pct) << "%)\n";
    std::cerr << "Account biggest daily change: " << records[best_acct_idx].date_str << " ("
              << (best_acct_delta >= 0.0 ? "+" : "") << format_two_decimals(best_acct_delta) << ", "
              << (best_acct_pct >= 0.0 ? "+" : "") << format_two_decimals(best_acct_pct)
              << "%, trade=" << records[best_acct_idx].trade << ")\n";
    std::cerr << "Total fees paid: " << format_two_decimals(total_fees) << "\n";
}

}  // namespace

int main(int argc, char* argv[]) {
    std::string csv_path = "lab_prices.csv";
    StrategyConfig config;
    bool show_summary = false;

    try {
        for (int i = 1; i < argc; ++i) {
            std::string arg = argv[i];
            auto require_value = [&](const std::string& flag) -> std::string {
                if (i + 1 >= argc) {
                    throw std::runtime_error("Missing value for " + flag);
                }
                return argv[++i];
            };

            if (arg == "--csv") {
                csv_path = require_value(arg);
            } else if (arg == "--cash") {
                config.starting_cash = parse_strict_double(require_value(arg), arg);
            } else if (arg == "--buy-day") {
                config.buy_day = parse_strict_int(require_value(arg), arg);
            } else if (arg == "--sell-day") {
                config.sell_day = parse_strict_int(require_value(arg), arg);
            } else if (arg == "--shares") {
                config.shares_per_trade = parse_strict_int(require_value(arg), arg);
            } else if (arg == "--fee-rate") {
                config.fee_rate = parse_strict_double(require_value(arg), arg);
            } else if (arg == "--summary") {
                show_summary = true;
            } else {
                throw std::runtime_error("Unknown option: " + arg);
            }
        }

        std::vector<PriceBar> bars = load_prices(csv_path);
        std::vector<DailyRecord> records = run_backtest(bars, config);

        for (const auto& rec : records) {
            std::cout << rec.date_str << " " << rec.trade << " " << rec.shares << " "
                      << format_two_decimals(rec.fee) << " "
                      << format_two_decimals(rec.cash) << " "
                      << format_two_decimals(rec.equity) << " ";
            if (rec.simple_return_pct.has_value() && rec.log_return_pct.has_value()) {
                std::cout << format_two_decimals(*rec.simple_return_pct) << " "
                          << format_two_decimals(*rec.log_return_pct);
            } else {
                std::cout << "NA NA";
            }
            std::cout << "\n";
        }

        if (show_summary) {
            print_summary(bars, records, config);
        }
    } catch (const std::exception& err) {
        std::cerr << "Error: " << err.what() << "\n";
        return 1;
    }
    return 0;
}
