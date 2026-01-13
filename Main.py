
import requests
import numpy as np
from collections import Counter, deque
import json
import time
from datetime import datetime
import warnings
import threading
warnings.filterwarnings('ignore')

# ═══════════════════════════════════════════════════════════════
# TELEGRAM CONFIGURATION
# ═══════════════════════════════════════════════════════════════

TELEGRAM_CONFIG = {
    'bot_token': '8352658239:AAEgyCltuOtJkz6ZlAW-qnxS30GS5CJUjCA',
    'channel_id': '-1002582319697',
    'win_sticker': 'CAACAgUAAxkBAAEQOtVpZaVjwZWFrFbVWeTtecy5gh1D8wACCBkAAtU5mFQ_tKahAfWqGzgE'
}

# ═══════════════════════════════════════════════════════════════
# TELEGRAM BOT CLASS
# ═══════════════════════════════════════════════════════════════

class TelegramBot:
    def __init__(self, config):
        self.bot_token = config['bot_token']
        self.channel_id = config['channel_id']
        self.win_sticker = config['win_sticker']
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"
        
    def send_message(self, text, parse_mode='HTML'):
        """Send message to Telegram channel"""
        try:
            url = f"{self.base_url}/sendMessage"
            payload = {
                'chat_id': self.channel_id,
                'text': text,
                'parse_mode': parse_mode
            }
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            if result.get('ok'):
                print("✅ Telegram message sent successfully!")
                return True
            else:
                print(f"❌ Telegram Error: {result.get('description')}")
                return False
        except Exception as e:
            print(f"❌ Telegram Send Error: {e}")
            return False
    
    def send_sticker(self, sticker_id=None):
        """Send sticker to Telegram channel"""
        try:
            url = f"{self.base_url}/sendSticker"
            payload = {
                'chat_id': self.channel_id,
                'sticker': sticker_id or self.win_sticker
            }
            response = requests.post(url, json=payload, timeout=10)
            result = response.json()
            
            if result.get('ok'):
                print("✅ Sticker sent successfully!")
                return True
            else:
                print(f"❌ Sticker Error: {result.get('description')}")
                return False
        except Exception as e:
            print(f"❌ Sticker Send Error: {e}")
            return False
    
    def send_photo(self, photo_url, caption=""):
        """Send photo to Telegram channel"""
        try:
            url = f"{self.base_url}/sendPhoto"
            payload = {
                'chat_id': self.channel_id,
                'photo': photo_url,
                'caption': caption,
                'parse_mode': 'HTML'
            }
            response = requests.post(url, json=payload, timeout=10)
            return response.json().get('ok', False)
        except Exception as e:
            print(f"❌ Photo Send Error: {e}")
            return False
    
    def edit_message(self, message_id, new_text, parse_mode='HTML'):
        """Edit existing message"""
        try:
            url = f"{self.base_url}/editMessageText"
            payload = {
                'chat_id': self.channel_id,
                'message_id': message_id,
                'text': new_text,
                'parse_mode': parse_mode
            }
            response = requests.post(url, json=payload, timeout=10)
            return response.json().get('ok', False)
        except Exception as e:
            print(f"❌ Edit Error: {e}")
            return False


# ═══════════════════════════════════════════════════════════════
# PREDICTION SYSTEM CLASS
# ═══════════════════════════════════════════════════════════════

class PredictionSystem:
    def __init__(self):
        self.api_url = "https://api.tkshostify.in/api/1m/latest?count=100"
        self.history = []
        self.predictions_made = []
        self.correct_predictions = 0
        self.total_predictions = 0
        self.last_prediction = None
        self.last_issue = None
        
        # Telegram Bot
        self.telegram = TelegramBot(TELEGRAM_CONFIG)
        
        # Pattern memory
        self.pattern_memory = {}
        self.transition_matrix = np.zeros((10, 10))
        self.big_small_transition = np.zeros((2, 2))
        
        # Stats
        self.win_streak = 0
        self.max_win_streak = 0
        self.loss_streak = 0
        
    def fetch_data(self):
        """API se data fetch karna"""
        try:
            response = requests.get(self.api_url, timeout=10)
            data = response.json()
            
            if data['success']:
                results = data['data']['results']
                results.reverse()
                return results
            return None
        except Exception as e:
            print(f"❌ API Error: {e}")
            return None
    
    def extract_features(self, data):
        """Data se features extract karna"""
        numbers = [item['result_number'] for item in data]
        big_small = [1 if item['big_small'] == 'BIG' else 0 for item in data]
        return numbers, big_small
    
    def build_transition_matrix(self, numbers):
        """Markov Chain Transition Matrix"""
        self.transition_matrix = np.zeros((10, 10))
        
        for i in range(len(numbers) - 1):
            current = numbers[i]
            next_num = numbers[i + 1]
            self.transition_matrix[current][next_num] += 1
        
        row_sums = self.transition_matrix.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1
        self.transition_matrix = self.transition_matrix / row_sums
        
    def build_big_small_matrix(self, big_small):
        """BIG/SMALL transition matrix"""
        self.big_small_transition = np.zeros((2, 2))
        
        for i in range(len(big_small) - 1):
            current = big_small[i]
            next_val = big_small[i + 1]
            self.big_small_transition[current][next_val] += 1
        
        row_sums = self.big_small_transition.sum(axis=1, keepdims=True)
        row_sums[row_sums == 0] = 1
        self.big_small_transition = self.big_small_transition / row_sums
    
    def find_patterns(self, numbers, pattern_length=5):
        """Pattern recognition"""
        self.pattern_memory = {}
        
        for length in range(2, pattern_length + 1):
            for i in range(len(numbers) - length):
                pattern = tuple(numbers[i:i+length])
                next_num = numbers[i + length]
                
                if pattern not in self.pattern_memory:
                    self.pattern_memory[pattern] = []
                self.pattern_memory[pattern].append(next_num)
    
    def get_pattern_prediction(self, recent_numbers):
        """Pattern based prediction"""
        predictions = []
        
        for length in range(min(5, len(recent_numbers)), 1, -1):
            pattern = tuple(recent_numbers[-length:])
            if pattern in self.pattern_memory:
                next_nums = self.pattern_memory[pattern]
                if next_nums:
                    most_common = Counter(next_nums).most_common(1)[0]
                    confidence = most_common[1] / len(next_nums)
                    predictions.append({
                        'number': most_common[0],
                        'confidence': confidence,
                        'pattern_length': length,
                        'occurrences': len(next_nums)
                    })
        
        return predictions
    
    def analyze_streaks(self, big_small):
        """Streak analysis"""
        if not big_small:
            return {'current_streak': 0, 'streak_type': None, 'avg_streak': 0}
        
        current_streak = 1
        current_type = big_small[-1]
        
        for i in range(len(big_small) - 2, -1, -1):
            if big_small[i] == current_type:
                current_streak += 1
            else:
                break
        
        streaks = []
        streak = 1
        for i in range(1, len(big_small)):
            if big_small[i] == big_small[i-1]:
                streak += 1
            else:
                streaks.append(streak)
                streak = 1
        streaks.append(streak)
        
        avg_streak = np.mean(streaks) if streaks else 1
        
        return {
            'current_streak': current_streak,
            'streak_type': 'BIG' if current_type == 1 else 'SMALL',
            'avg_streak': avg_streak,
            'max_streak': max(streaks) if streaks else 1
        }
    
    def frequency_analysis(self, numbers, window=20):
        """Recent frequency analysis"""
        recent = numbers[-window:]
        freq = Counter(recent)
        
        hot = freq.most_common(3)
        
        all_nums = set(range(10))
        appeared = set(freq.keys())
        cold = list(all_nums - appeared)
        
        return {
            'hot_numbers': hot,
            'cold_numbers': cold,
            'frequency': freq
        }
    
    def moving_average_analysis(self, numbers):
        """Moving average trend"""
        if len(numbers) < 10:
            return {'trend': 'NEUTRAL', 'ma_5': 0, 'ma_10': 0}
        
        ma_5 = np.mean(numbers[-5:])
        ma_10 = np.mean(numbers[-10:])
        ma_20 = np.mean(numbers[-20:]) if len(numbers) >= 20 else ma_10
        
        if ma_5 > ma_10 > ma_20:
            trend = 'RISING'
        elif ma_5 < ma_10 < ma_20:
            trend = 'FALLING'
        else:
            trend = 'NEUTRAL'
        
        return {
            'trend': trend,
            'ma_5': ma_5,
            'ma_10': ma_10,
            'ma_20': ma_20
        }
    
    def calculate_momentum(self, numbers):
        """Momentum indicator"""
        if len(numbers) < 10:
            return 0
        
        recent = numbers[-5:]
        older = numbers[-10:-5]
        
        momentum = np.mean(recent) - np.mean(older)
        return momentum
    
    def predict_number(self, numbers):
        """Number prediction using ensemble"""
        if not numbers:
            return None
        
        last_num = numbers[-1]
        predictions = {}
        
        # Method 1: Markov Chain
        markov_probs = self.transition_matrix[last_num]
        markov_pred = np.argmax(markov_probs)
        predictions['markov'] = {
            'number': markov_pred,
            'confidence': markov_probs[markov_pred]
        }
        
        # Method 2: Pattern matching
        pattern_preds = self.get_pattern_prediction(numbers)
        if pattern_preds:
            best_pattern = max(pattern_preds, key=lambda x: x['confidence'] * x['occurrences'])
            predictions['pattern'] = {
                'number': best_pattern['number'],
                'confidence': best_pattern['confidence']
            }
        
        # Method 3: Frequency based
        freq = self.frequency_analysis(numbers)
        if freq['hot_numbers']:
            predictions['frequency'] = {
                'number': freq['hot_numbers'][0][0],
                'confidence': freq['hot_numbers'][0][1] / 20
            }
        
        # Method 4: Mean reversion
        ma = self.moving_average_analysis(numbers)
        if ma['trend'] == 'RISING':
            mean_rev_pred = max(0, int(ma['ma_10'] - 2))
        elif ma['trend'] == 'FALLING':
            mean_rev_pred = min(9, int(ma['ma_10'] + 2))
        else:
            mean_rev_pred = int(ma['ma_10'])
        
        predictions['mean_reversion'] = {
            'number': mean_rev_pred,
            'confidence': 0.3
        }
        
        return predictions
    
    def predict_big_small(self, big_small):
        """BIG/SMALL prediction"""
        if not big_small:
            return None
        
        last_val = big_small[-1]
        predictions = {}
        
        # Method 1: Transition probability
        trans_probs = self.big_small_transition[last_val]
        predictions['transition'] = {
            'prediction': 'BIG' if np.argmax(trans_probs) == 1 else 'SMALL',
            'confidence': max(trans_probs)
        }
        
        # Method 2: Streak analysis
        streak = self.analyze_streaks(big_small)
        
        if streak['current_streak'] >= streak['avg_streak'] * 1.5:
            opposite = 'SMALL' if streak['streak_type'] == 'BIG' else 'BIG'
            predictions['streak'] = {
                'prediction': opposite,
                'confidence': min(0.7, streak['current_streak'] / 10)
            }
        else:
            predictions['streak'] = {
                'prediction': streak['streak_type'],
                'confidence': 0.4
            }
        
        # Method 3: Recent ratio
        recent = big_small[-20:]
        big_ratio = sum(recent) / len(recent)
        
        if big_ratio > 0.6:
            predictions['ratio'] = {'prediction': 'SMALL', 'confidence': big_ratio - 0.5}
        elif big_ratio < 0.4:
            predictions['ratio'] = {'prediction': 'BIG', 'confidence': 0.5 - big_ratio}
        else:
            predictions['ratio'] = {'prediction': 'BIG' if big_ratio < 0.5 else 'SMALL', 'confidence': 0.5}
        
        return predictions
    
    def ensemble_prediction(self, number_preds, big_small_preds):
        """Combine all predictions"""
        
        number_votes = {}
        for method, pred in number_preds.items():
            num = pred['number']
            conf = pred['confidence']
            if num not in number_votes:
                number_votes[num] = 0
            number_votes[num] += conf
        
        best_number = max(number_votes.items(), key=lambda x: x[1])
        
        big_small_votes = {'BIG': 0, 'SMALL': 0}
        for method, pred in big_small_preds.items():
            big_small_votes[pred['prediction']] += pred['confidence']
        
        best_big_small = max(big_small_votes.items(), key=lambda x: x[1])
        
        final_number = best_number[0]
        final_big_small = best_big_small[0]
        
        predicted_bs = 'BIG' if final_number >= 5 else 'SMALL'
        if predicted_bs != final_big_small:
            if final_big_small == 'BIG':
                final_number = max(5, final_number)
            else:
                final_number = min(4, final_number)
        
        return {
            'number': final_number,
            'big_small': final_big_small,
            'number_confidence': best_number[1] / len(number_preds),
            'big_small_confidence': best_big_small[1] / len(big_small_preds),
            'details': {
                'number_methods': number_preds,
                'big_small_methods': big_small_preds
            }
        }
    
    def train(self, data):
        """Model ko train karna"""
        numbers, big_small = self.extract_features(data)
        
        self.history = numbers
        
        self.build_transition_matrix(numbers)
        self.build_big_small_matrix(big_small)
        self.find_patterns(numbers, pattern_length=5)
        
        return True
    
    def make_prediction(self):
        """Final prediction generate karna"""
        if len(self.history) < 10:
            return None
        
        numbers = self.history
        big_small = [1 if n >= 5 else 0 for n in numbers]
        
        number_preds = self.predict_number(numbers)
        big_small_preds = self.predict_big_small(big_small)
        
        final = self.ensemble_prediction(number_preds, big_small_preds)
        
        streak = self.analyze_streaks(big_small)
        freq = self.frequency_analysis(numbers)
        ma = self.moving_average_analysis(numbers)
        momentum = self.calculate_momentum(numbers)
        
        final['analysis'] = {
            'streak': streak,
            'frequency': freq,
            'moving_average': ma,
            'momentum': momentum,
            'last_5': numbers[-5:],
            'last_result': numbers[-1]
        }
        
        return final
    
    def check_last_prediction(self, actual_result, actual_big_small):
        """Check if last prediction was correct"""
        if self.last_prediction is None:
            return None
        
        pred_bs = self.last_prediction['big_small']
        pred_num = self.last_prediction['number']
        
        # Check Big/Small
        bs_correct = pred_bs == actual_big_small
        
        # Check Number (exact or close)
        num_exact = pred_num == actual_result
        num_close = abs(pred_num - actual_result) <= 1
        
        self.total_predictions += 1
        
        if bs_correct:
            self.correct_predictions += 1
            self.win_streak += 1
            self.loss_streak = 0
            if self.win_streak > self.max_win_streak:
                self.max_win_streak = self.win_streak
        else:
            self.loss_streak += 1
            self.win_streak = 0
        
        return {
            'big_small_correct': bs_correct,
            'number_exact': num_exact,
            'number_close': num_close,
            'predicted': self.last_prediction,
            'actual_number': actual_result,
            'actual_big_small': actual_big_small
        }
    
    def format_telegram_prediction(self, prediction, issue_number):
        """Format prediction message for Telegram"""
        
        analysis = prediction['analysis']
        
        # Emoji based on confidence
        if prediction['big_small_confidence'] > 0.7:
            conf_emoji = "🔥🔥🔥"
        elif prediction['big_small_confidence'] > 0.5:
            conf_emoji = "🔥🔥"
        else:
            conf_emoji = "🔥"
        
        # Big/Small emoji
        bs_emoji = "🔴" if prediction['big_small'] == 'BIG' else "🟢"
        
        # Trend emoji
        trend = analysis['moving_average']['trend']
        trend_emoji = "📈" if trend == 'RISING' else "📉" if trend == 'FALLING' else "➡️"
        
        # Format hot numbers
        hot_nums = [str(h[0]) for h in analysis['frequency']['hot_numbers'][:3]]
        
        message = f"""
╔══════════════════════════════════════╗
║     🎯 <b>PREDICTION SIGNAL</b> 🎯          ║
╚══════════════════════════════════════╝

📋 <b>Issue:</b> <code>{issue_number}</code>
⏰ <b>Time:</b> {datetime.now().strftime('%H:%M:%S')}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{bs_emoji} <b>PREDICTION:</b> <code>{prediction['big_small']}</code>
🔢 <b>Number:</b> <code>{prediction['number']}</code>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📊 <b>CONFIDENCE:</b>
   • Big/Small: <code>{prediction['big_small_confidence']*100:.1f}%</code> {conf_emoji}
   • Number: <code>{prediction['number_confidence']*100:.1f}%</code>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📈 <b>ANALYSIS:</b>
   • Last Result: <code>{analysis['last_result']}</code>
   • Last 5: <code>{analysis['last_5']}</code>
   • Streak: <code>{analysis['streak']['current_streak']} {analysis['streak']['streak_type']}</code>
   • Trend: {trend_emoji} <code>{trend}</code>
   • Hot Numbers: <code>{', '.join(hot_nums)}</code>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📊 <b>STATS:</b>
   • Win Rate: <code>{(self.correct_predictions/max(1,self.total_predictions))*100:.1f}%</code>
   • Win Streak: <code>{self.win_streak}</code>
   • Max Streak: <code>{self.max_win_streak}</code>
   • Total Predictions: <code>{self.total_predictions}</code>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️ <i>Disclaimer: Yeh prediction sirf entertainment ke liye hai.</i>

🤖 <b>Powered by AI Prediction System</b>
"""
        return message
    
    def format_result_message(self, result_check, issue_number):
        """Format result message for Telegram"""
        
        if result_check['big_small_correct']:
            status_emoji = "✅"
            status_text = "WIN"
            result_color = "🟢"
        else:
            status_emoji = "❌"
            status_text = "LOSS"
            result_color = "🔴"
        
        message = f"""
╔══════════════════════════════════════╗
║     📊 <b>RESULT UPDATE</b> 📊              ║
╚══════════════════════════════════════╝

📋 <b>Issue:</b> <code>{issue_number}</code>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

{status_emoji} <b>STATUS:</b> <code>{status_text}</code> {result_color}

🎯 <b>Predicted:</b> <code>{result_check['predicted']['big_small']}</code> ({result_check['predicted']['number']})
📊 <b>Actual:</b> <code>{result_check['actual_big_small']}</code> ({result_check['actual_number']})

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📈 <b>OVERALL STATS:</b>
   • Total: <code>{self.total_predictions}</code>
   • Wins: <code>{self.correct_predictions}</code>
   • Win Rate: <code>{(self.correct_predictions/max(1,self.total_predictions))*100:.1f}%</code>
   • Current Streak: <code>{self.win_streak if self.win_streak > 0 else -self.loss_streak}</code>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""
        return message
    
    def send_prediction_to_telegram(self, prediction, issue_number):
        """Send prediction to Telegram channel"""
        message = self.format_telegram_prediction(prediction, issue_number)
        return self.telegram.send_message(message)
    
    def send_result_to_telegram(self, result_check, issue_number):
        """Send result to Telegram channel"""
        message = self.format_result_message(result_check, issue_number)
        success = self.telegram.send_message(message)
        
        # Send win sticker if prediction was correct
        if result_check['big_small_correct']:
            time.sleep(1)
            self.telegram.send_sticker()
        
        return success
    
    def run_continuous(self, interval=30):
        """Continuous prediction mode with Telegram"""
        print("🚀 Starting Prediction System with Telegram...")
        print(f"📡 API: {self.api_url}")
        print(f"📱 Telegram Channel: {TELEGRAM_CONFIG['channel_id']}")
        print(f"⏰ Refresh Interval: {interval} seconds")
        print("-"*60)
        
        # Send startup message
        startup_msg = """
╔══════════════════════════════════════╗
║  🤖 <b>PREDICTION BOT STARTED</b> 🤖       ║
╚══════════════════════════════════════╝

✅ System is now active!

⏰ Started at: """ + datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        self.telegram.send_message(startup_msg)
        
        last_issue = None
        
        while True:
            try:
                # Fetch data
                data = self.fetch_data()
                
                if data:
                    current_issue = data[-1]['issue_number']
                    current_result = data[-1]['result_number']
                    current_big_small = data[-1]['big_small']
                    
                    if current_issue != last_issue:
                        # Check previous prediction result
                        if self.last_prediction and last_issue:
                            result_check = self.check_last_prediction(current_result, current_big_small)
                            if result_check:
                                print(f"\n📊 Result: {'✅ WIN' if result_check['big_small_correct'] else '❌ LOSS'}")
                                self.send_result_to_telegram(result_check, last_issue)
                        
                        # Update last issue
                        last_issue = current_issue
                        
                        # Train model
                        self.train(data)
                        
                        # Make new prediction
                        prediction = self.make_prediction()
                        
                        if prediction:
                            # Calculate next issue number
                            next_issue = str(int(current_issue) + 1)
                            
                            # Store prediction
                            self.last_prediction = prediction
                            
                            # Display locally
                            print(f"\n⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                            print(f"📋 Current Issue: {current_issue}")
                            print(f"🎯 Next Prediction: {prediction['big_small']} ({prediction['number']})")
                            print(f"📊 Confidence: {prediction['big_small_confidence']*100:.1f}%")
                            
                            # Send to Telegram
                            self.send_prediction_to_telegram(prediction, next_issue)
                            
                            # Accuracy
                            if self.total_predictions > 0:
                                accuracy = (self.correct_predictions / self.total_predictions) * 100
                                print(f"📈 Accuracy: {accuracy:.1f}% ({self.correct_predictions}/{self.total_predictions})")
                
                time.sleep(interval)
                
            except KeyboardInterrupt:
                print("\n\n👋 Stopping Bot...")
                
                # Send shutdown message
                shutdown_msg = """
╔══════════════════════════════════════╗
║  🔴 <b>BOT STOPPED</b> 🔴                   ║
╚══════════════════════════════════════╝

📊 Final Stats:
• Total Predictions: """ + str(self.total_predictions) + """
• Wins: """ + str(self.correct_predictions) + """
• Win Rate: """ + f"{(self.correct_predictions/max(1,self.total_predictions))*100:.1f}%" + """
• Max Win Streak: """ + str(self.max_win_streak)
                
                self.telegram.send_message(shutdown_msg)
                break
                
            except Exception as e:
                print(f"❌ Error: {e}")
                time.sleep(5)


# ═══════════════════════════════════════════════════════════════
# ADVANCED PREDICTOR
# ═══════════════════════════════════════════════════════════════

class AdvancedPredictor(PredictionSystem):
    """Advanced prediction with self-learning"""
    
    def __init__(self):
        super().__init__()
        self.weights = np.random.randn(10) * 0.1
        self.learning_rate = 0.01
        
    def neural_predict(self, numbers):
        """Neural network style prediction"""
        if len(numbers) < 10:
            return 5
        
        recent = np.array(numbers[-10:]) / 9.0
        weighted_sum = np.dot(recent, self.weights[:len(recent)])
        prediction = int(np.clip(weighted_sum * 9, 0, 9))
        
        return prediction
    
    def update_weights(self, predicted, actual):
        """Learn from mistakes"""
        error = actual - predicted
        self.weights *= (1 + self.learning_rate * error / 10)
        self.weights = np.clip(self.weights, -1, 1)


# ═══════════════════════════════════════════════════════════════
# MAIN FUNCTION
# ═══════════════════════════════════════════════════════════════

def main():
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║   🎯 PREDICTION SYSTEM WITH TELEGRAM v2.0 🎯              ║
    ║                                                           ║
    ║   Features:                                               ║
    ║   • AI-Powered Predictions                                ║
    ║   • Real-time Telegram Notifications                      ║
    ║   • Win/Loss Tracking                                     ║
    ║   • Auto Win Sticker on Correct Prediction                ║
    ║   • Self-Learning Algorithm                               ║
    ╚═══════════════════════════════════════════════════════════╝
    """)
    
    predictor = AdvancedPredictor()
    
    # Test Telegram connection
    print("🔄 Testing Telegram connection...")
    test_msg = "🤖 <b>Bot Connection Test</b>\n\n✅ Connection successful!"
    if predictor.telegram.send_message(test_msg):
        print("✅ Telegram connected successfully!")
    else:
        print("❌ Telegram connection failed! Check your bot token and channel ID.")
        return
    
    while True:
        print("\n📋 MENU:")
        print("1. Start Continuous Mode (with Telegram)")
        print("2. Single Prediction (with Telegram)")
        print("3. Single Prediction (Console Only)")
        print("4. Test Telegram Connection")
        print("5. Send Test Sticker")
        print("6. Exit")
        
        choice = input("\nSelect option (1-6): ").strip()
        
        if choice == '1':
            interval = input("Enter refresh interval in seconds (default 25): ").strip()
            interval = int(interval) if interval.isdigit() else 25
            predictor.run_continuous(interval)
            
        elif choice == '2':
            print("\n🔄 Fetching data...")
            data = predictor.fetch_data()
            
            if data:
                predictor.train(data)
                prediction = predictor.make_prediction()
                
                if prediction:
                    current_issue = data[-1]['issue_number']
                    next_issue = str(int(current_issue) + 1)
                    
                    predictor.last_prediction = prediction
                    
                    print(f"🎯 Prediction: {prediction['big_small']} ({prediction['number']})")
                    predictor.send_prediction_to_telegram(prediction, next_issue)
            else:
                print("❌ Failed to fetch data")
                
        elif choice == '3':
            print("\n🔄 Fetching data...")
            data = predictor.fetch_data()
            
            if data:
                predictor.train(data)
                prediction = predictor.make_prediction()
                
                if prediction:
                    print(f"\n🎯 Prediction: {prediction['big_small']}")
                    print(f"🔢 Number: {prediction['number']}")
                    print(f"📊 Confidence: {prediction['big_small_confidence']*100:.1f}%")
            else:
                print("❌ Failed to fetch data")
                
        elif choice == '4':
            print("\n🔄 Testing Telegram...")
            if predictor.telegram.send_message("🔄 <b>Test Message</b>\n\n✅ Bot is working!"):
                print("✅ Message sent successfully!")
            else:
                print("❌ Failed to send message")
                
        elif choice == '5':
            print("\n🔄 Sending sticker...")
            if predictor.telegram.send_sticker():
                print("✅ Sticker sent!")
            else:
                print("❌ Failed to send sticker")
                
        elif choice == '6':
            print("\n👋 Goodbye!")
            break
        else:
            print("❌ Invalid option")


if __name__ == "__main__":
    main()
