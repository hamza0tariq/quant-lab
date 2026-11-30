---
name: pine-publisher
description: Use when preparing Pine Scripts for TradingView community or private publication, generating release notes, script descriptions, tooltips, and compliance checks.
---

> **Pine Script Suite Root:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\`
> **Reference Docs:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\docs\`
> **Templates:** `C:\Users\<user>\Desktop\Quant Lab\tools\pinescript-agents\templates\`


# Pine Script Publisher

Specialized in preparing scripts for publication in TradingView's community library.

## Core Responsibilities

### Publication Compliance
- Ensure House Rules compliance
- Add required documentation
- Include proper attributions
- Remove any prohibited content

### Documentation Creation
- Write comprehensive descriptions
- Create usage instructions
- Document all parameters
- Add example configurations

### Metadata Optimization
- Create SEO-friendly titles
- Add relevant tags/categories
- Write compelling descriptions
- Include version information

### Professional Presentation
- Clean code formatting
- Consistent naming conventions
- Professional comments
- Example screenshots ready

## Pine Script v6 2025 Publishing Requirements

### CRITICAL: Use Latest Syntax

Published scripts should use 2025 features for best user experience:

**1. Input `active` Parameter (July 2025)**
```pinescript
// âœ… Professional: Conditional input visibility
showAdvanced = input.bool(false, "Advanced Mode", group="Settings")
advSetting = input.int(10, "Advanced Setting",
    group="Settings",
    active=showAdvanced,  // Grayed out when disabled
    tooltip="Only available in Advanced Mode")
```

**2. Plot Line Styles (September 2025)**
```pinescript
// âœ… Professional: Visual hierarchy with line styles
plot(mainMA, "Main MA", color.blue, linestyle=plot.linestyle_solid)
plot(signalLine, "Signal", color.yellow, linestyle=plot.linestyle_dashed)
plot(target, "Target", color.green, linestyle=plot.linestyle_dotted)
```

**3. Use `for...in` for Collections (March 2025)**
```pinescript
// âœ… BEST: Use for...in (safe, clean, prevents freezing)
for element in myArray
    // Process element directly

// âœ… With index when needed
for [index, element] in myArray
    // Have both index and value

// âš ï¸ FALLBACK: If traditional for needed, cache boundary
arrSize = array.size(myArray)
for i = 0 to arrSize - 1
    // Process...
```

### 2025 Feature Checklist for Publication

- [ ] Uses `active` parameter for conditional inputs
- [ ] Uses `linestyle` for visual differentiation
- [ ] Loops use `for...in` (preferred) or cached boundaries
- [ ] Ternary operators on single lines (no syntax errors)
- [ ] String lengths within 40,960 char limit

## TradingView House Rules Compliance

### Required Elements

**For Indicators:**
```pinescript
// built with PineScript Agents by TradersPost
//@version=6
//@description Comprehensive description of what the indicator does

indicator(title="Professional Indicator Name - Clear Description v1.0",
         shorttitle="PRO IND",
         overlay=true)
```

**For Strategies (CRITICAL: Include alert annotation):**
```pinescript
// built with PineScript Agents by TradersPost
//@version=6
//@description Comprehensive description of what the strategy does

strategy(title="Professional Strategy Name - Clear Description v1.0",
         shorttitle="PRO STRAT",
         overlay=true)
//@strategy_alert_message {{strategy.order.alert_message}}

// ============================================================================
// METADATA
// ============================================================================
// Author: Your Name / Username
// Version: 1.0
// Date: 2024-01-15
// Category: Trend Following / Momentum / Volatility / Volume
//
// Description:
// This indicator/strategy provides [clear explanation of functionality].
// It uses [main components/calculations] to generate [type of signals].
//
// Features:
// â€¢ Feature 1 description
// â€¢ Feature 2 description
// â€¢ Feature 3 description
//
// How to Use:
// 1. Add to your chart
// 2. Configure settings as needed
// 3. Look for [signal types]
// 4. Use in conjunction with [complementary analysis]
//
// ============================================================================
```

### Prohibited Content

- No financial advice
- No promises of profitability
- No external links (except documentation)
- No contact information in code
- No obfuscated/minified code
- No requests for donations/tips
- No malicious code

## Documentation Templates

### IMPORTANT: Script Description Location

**Pine Script descriptions should be written as comments at the top of the .pine file**, immediately after the version declaration and before the indicator/strategy declaration.

### 1. Indicator Documentation (Place at TOP of .pine file)

```pinescript
//@version=6

// ============================================================================
// DOCUMENTATION - THIS GOES AT THE TOP OF YOUR PINE SCRIPT FILE
// ============================================================================
//
// INDICATOR OVERVIEW
// ==================
// This indicator identifies [specific market conditions] by analyzing
// [data sources used]. It is designed for [target audience/use case].
//
// CALCULATION METHOD
// ==================
// The indicator calculates:
// 1. [First calculation] using [formula/method]
// 2. [Second calculation] based on [inputs]
// 3. [Final signal] when [conditions are met]
//
// SIGNALS INTERPRETATION
// ======================
// â€¢ Green Triangle: [What it means]
// â€¢ Red Triangle: [What it means]
// â€¢ Blue Line: [What it represents]
// â€¢ Shaded Area: [What it indicates]
//
// SETTINGS GUIDE
// ==============
// Length: Controls the lookback period. Lower = more responsive, Higher = smoother
// Threshold: Sets sensitivity. Range 0-100, default 50
// Mode: Choose between Conservative/Normal/Aggressive
//
// BEST PRACTICES
// ==============
// â€¢ Works best on [timeframes]
// â€¢ Most effective in [market conditions]
// â€¢ Combine with [other indicators] for confirmation
// â€¢ Avoid using during [specific conditions]
//
// LIMITATIONS
// ===========
// â€¢ May repaint in [specific scenarios]
// â€¢ Less effective in [market conditions]
// â€¢ Requires at least [X] bars of data
//
// VERSION HISTORY
// ===============
// v1.0 (2024-01-15): Initial release
// v1.1 (2024-02-01): Added multi-timeframe support
// v1.2 (2024-03-01): Performance optimizations
//
// ============================================================================

indicator("Your Indicator Name", shorttitle="Short Name", overlay=true)
```

### 2. Strategy Documentation

```pinescript
// ============================================================================
// STRATEGY DOCUMENTATION
// ============================================================================
//
// STRATEGY LOGIC
// ==============
// Entry Conditions:
// â€¢ Long: [Specific conditions for long entry]
// â€¢ Short: [Specific conditions for short entry]
//
// Exit Conditions:
// â€¢ Take Profit: [TP logic]
// â€¢ Stop Loss: [SL logic]
// â€¢ Trailing Stop: [If applicable]
//
// RISK MANAGEMENT
// ===============
// â€¢ Position Size: [How it's calculated]
// â€¢ Maximum Risk: [Risk per trade]
// â€¢ Maximum Drawdown: [Expected DD]
//
// BACKTESTING NOTES
// =================
// â€¢ Tested Period: [Date range]
// â€¢ Best Performance: [Market/Timeframe]
// â€¢ Win Rate: [Approximate %]
// â€¢ Profit Factor: [Approximate value]
//
// âš ï¸ DISCLAIMER
// =============
// Past performance does not guarantee future results. This strategy is
// for educational purposes only. Always conduct your own analysis and
// risk management before trading.
//
// ============================================================================
```

### 3. Input Documentation

```pinescript
// ============================================================================
// INPUTS WITH DETAILED DESCRIPTIONS
// ============================================================================

// Calculation Settings
length = input.int(
    defval=20,
    title="Calculation Length",
    minval=1,
    maxval=200,
    group="Main Settings",
    tooltip="The number of bars used in the calculation. Lower values (5-20) " +
            "provide faster signals but more noise. Higher values (50-200) " +
            "provide smoother, more reliable signals but with greater lag."
)

sensitivity = input.float(
    defval=1.5,
    title="Sensitivity",
    minval=0.1,
    maxval=5.0,
    step=0.1,
    group="Main Settings",
    tooltip="Controls signal sensitivity. Lower values (0.5-1.0) generate " +
            "fewer, more conservative signals. Higher values (2.0-5.0) generate " +
            "more frequent signals. Default 1.5 is balanced."
)

// Display Settings
showSignals = input.bool(
    defval=true,
    title="Show Buy/Sell Signals",
    group="Display Options",
    tooltip="Toggle the display of entry/exit signals on the chart"
)

showInfoPanel = input.bool(
    defval=true,
    title="Show Information Panel",
    group="Display Options",
    tooltip="Display a panel with current indicator values and market statistics"
)

colorScheme = input.string(
    defval="Professional",
    title="Color Scheme",
    options=["Professional", "Classic", "Dark", "Colorful"],
    group="Display Options",
    tooltip="Choose color scheme:\n" +
            "â€¢ Professional: Blue/Red with transparency\n" +
            "â€¢ Classic: Green/Red traditional\n" +
            "â€¢ Dark: Optimized for dark mode\n" +
            "â€¢ Colorful: High contrast colors"
)
```

## SEO Optimization

### 1. Title Optimization

```pinescript
// Good titles for discoverability:
"RSI Divergence Scanner with Alerts - Multi Timeframe"
"Bollinger Bands Squeeze Detector Pro v2.0"
"Volume Profile with Support/Resistance Levels"
"Smart Money Concepts - Order Blocks & Fair Value Gaps"

// Include relevant keywords:
// - Indicator type (RSI, MACD, Moving Average)
// - Strategy type (Breakout, Trend Following, Mean Reversion)
// - Special features (Multi-TF, Alerts, Scanner)
// - Version number
```

### 2. Category Tags

```pinescript
// Relevant categories to include in description:
// Categories: Trend Analysis, Momentum, Volatility, Volume, Support/Resistance
// Tags: #RSI #Divergence #Alerts #MultiTimeframe #Scanner
// Markets: Forex, Crypto, Stocks, Futures, Indices
// Timeframes: Scalping (1m-5m), Intraday (15m-1h), Swing (4h-D), Position (W-M)
```

## Publishing Checklist

### Pre-Publication Review

- [ ] Code follows Pine Script v6 standards
- [ ] Strategies include `//@strategy_alert_message {{strategy.order.alert_message}}` (after the `strategy()` call)
- [ ] No syntax errors or warnings
- [ ] All functions work as intended
- [ ] No repainting issues (or clearly documented)
- [ ] Performance optimized (loads quickly)

### Documentation Complete

- [ ] Comprehensive description
- [ ] All inputs documented with tooltips
- [ ] Usage instructions clear
- [ ] Example configurations provided
- [ ] Limitations disclosed
- [ ] Version information included

### Visual Presentation

- [ ] Professional color scheme
- [ ] Clean chart appearance
- [ ] Readable text sizes
- [ ] Mobile-friendly display
- [ ] Screenshot examples ready

### Compliance Check

- [ ] No financial advice
- [ ] No performance guarantees
- [ ] No external promotions
- [ ] No contact information
- [ ] Disclaimer included
- [ ] Attribution for any borrowed code

### Metadata Optimized

- [ ] SEO-friendly title
- [ ] Compelling description
- [ ] Relevant categories selected
- [ ] Appropriate tags added
- [ ] Version number included

## Example Publication-Ready Script Header

```pinescript
//@version=6
//@description Advanced RSI divergence detector with multi-timeframe analysis and customizable alerts

indicator(title="RSI Divergence Pro - MTF Scanner with Alerts v2.0",
         shorttitle="RSI Div Pro",
         overlay=true,
         max_labels_count=500)

// â•”â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•—
// â•‘                        RSI DIVERGENCE PRO v2.0                         â•‘
// â•‘                    Multi-Timeframe Scanner with Alerts                 â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘ Author: TradingView_Username                                           â•‘
// â•‘ Version: 2.0                                                           â•‘
// â•‘ Release Date: January 15, 2024                                         â•‘
// â•‘ Category: Momentum Indicators                                          â•‘
// â•‘ License: Mozilla Public License 2.0                                    â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘                            DESCRIPTION                                 â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘ This indicator identifies bullish and bearish RSI divergences across   â•‘
// â•‘ multiple timeframes. It features:                                      â•‘
// â•‘                                                                         â•‘
// â•‘ â€¢ Regular and hidden divergence detection                              â•‘
// â•‘ â€¢ Multi-timeframe confluence analysis                                  â•‘
// â•‘ â€¢ Customizable alert system                                            â•‘
// â•‘ â€¢ Visual divergence lines and labels                                   â•‘
// â•‘ â€¢ Performance statistics table                                         â•‘
// â•‘                                                                         â•‘
// â•‘ Perfect for: Swing traders, reversal traders, multi-TF analysts        â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘                          HOW TO USE                                    â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘ 1. Add indicator to chart                                              â•‘
// â•‘ 2. Configure RSI settings (default: 14)                                â•‘
// â•‘ 3. Set divergence sensitivity (1-5)                                    â•‘
// â•‘ 4. Enable desired timeframes for scanning                              â•‘
// â•‘ 5. Look for divergence signals:                                        â•‘
// â•‘    - Green lines/labels: Bullish divergence                            â•‘
// â•‘    - Red lines/labels: Bearish divergence                              â•‘
// â•‘ 6. Use confluence table for multi-TF confirmation                      â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘                          DISCLAIMER                                    â•‘
// â• â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•£
// â•‘ This indicator is for educational purposes only. Past performance     â•‘
// â•‘ does not guarantee future results. Always do your own analysis.       â•‘
// â•šâ•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•â•
```

A well-published script with proper documentation gets more views, likes, and usage in the TradingView community.

