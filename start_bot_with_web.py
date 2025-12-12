#!/usr/bin/env python3
"""
Startup coordinator for Teams Bot Web Integration
"""

import subprocess
import time
import requests
import sys
import os
import signal
from pathlib import Path

class TeamsBotCoordinator:
    def __init__(self):
        self.web_process = None
        self.bot_process = None
        self.running = True
        self.web_app_port = 5174  # Default port
    
    def start_web_app(self):
        """Start the Vite web application"""
        print("🚀 Starting web application...")
        
        # Change to web directory
        web_dir = Path("web")
        if not web_dir.exists():
            print("❌ Web directory not found!")
            return False
        
        try:
            # Start the web application
            if os.name == 'nt':  # Windows
                self.web_process = subprocess.Popen(
                    ["powershell", "-Command", "cd web; npm run dev"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
                )
            else:  # Unix-like
                self.web_process = subprocess.Popen(
                    ["npm", "run", "dev"],
                    cwd=web_dir,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    preexec_fn=os.setsid
                )
            
            print("⏳ Waiting for web application to start...")
            
            # Wait for web app to be ready and detect the actual port
            actual_port = None
            for attempt in range(30):  # 30 seconds timeout
                try:
                    # Check if process has output
                    if self.web_process.poll() is None:
                        # Read any available output to find the port
                        try:
                            line = self.web_process.stdout.readline()
                            if line:
                                print(f"[WEB] {line.strip()}")
                                # Look for port information in the output
                                if "Local:" in line and "http://localhost:" in line:
                                    import re
                                    port_match = re.search(r'http://localhost:(\d+)', line)
                                    if port_match:
                                        actual_port = int(port_match.group(1))
                                        print(f"📡 Detected web app running on port {actual_port}")
                        except:
                            pass
                    
                    # Try common ports if we haven't detected one yet
                    ports_to_try = [actual_port] if actual_port else [5174, 5175, 5176, 5177]
                    
                    for port in ports_to_try:
                        try:
                            response = requests.get(f"http://localhost:{port}", timeout=2)
                            if response.status_code == 200:
                                self.web_app_port = port
                                print(f"✅ Web application is ready on port {port}!")
                                return True
                        except requests.exceptions.RequestException:
                            continue
                    
                except Exception as e:
                    pass
                
                time.sleep(1)
            
            print("❌ Web application failed to start within 30 seconds")
            return False
            
        except Exception as e:
            print(f"❌ Failed to start web application: {e}")
            return False
    
    def start_teams_bot(self):
        """Start the Teams bot"""
        print("🤖 Starting Teams bot...")
        
        try:
            # Set environment variable for web app URL
            env = os.environ.copy()
            env["WEB_APP_URL"] = f"http://localhost:{self.web_app_port}"
            
            self.bot_process = subprocess.Popen(
                [sys.executable, "teams_bot.py"],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                bufsize=1,
                universal_newlines=True,
                env=env
            )
            
            print(f"✅ Teams bot started with web app URL: http://localhost:{self.web_app_port}")
            return True
            
        except Exception as e:
            print(f"❌ Failed to start Teams bot: {e}")
            return False
    
    def monitor_processes(self):
        """Monitor both processes and handle output"""
        print("👀 Monitoring processes...")
        
        while self.running:
            try:
                # Check if web process is still running
                if self.web_process and self.web_process.poll() is not None:
                    print("⚠️ Web application process ended")
                    break
                
                # Check if bot process is still running and get output
                if self.bot_process:
                    if self.bot_process.poll() is not None:
                        print("⚠️ Teams bot process ended")
                        break
                    
                    # Read bot output line by line
                    try:
                        line = self.bot_process.stdout.readline()
                        if line:
                            print(f"[BOT] {line.strip()}")
                    except:
                        pass
                
                time.sleep(0.5)
                
            except KeyboardInterrupt:
                print("\n🛑 Received interrupt signal")
                self.running = False
                break
    
    def stop_processes(self):
        """Stop both processes gracefully"""
        print("🛑 Stopping processes...")
        
        # Stop bot process
        if self.bot_process:
            try:
                self.bot_process.terminate()
                self.bot_process.wait(timeout=10)
                print("✅ Teams bot stopped")
            except subprocess.TimeoutExpired:
                print("⚠️ Force killing Teams bot")
                self.bot_process.kill()
            except Exception as e:
                print(f"⚠️ Error stopping bot: {e}")
        
        # Stop web process
        if self.web_process:
            try:
                if os.name == 'nt':  # Windows
                    self.web_process.terminate()
                else:  # Unix-like
                    os.killpg(os.getpgid(self.web_process.pid), signal.SIGTERM)
                
                self.web_process.wait(timeout=10)
                print("✅ Web application stopped")
            except subprocess.TimeoutExpired:
                print("⚠️ Force killing web application")
                if os.name == 'nt':
                    self.web_process.kill()
                else:
                    os.killpg(os.getpgid(self.web_process.pid), signal.SIGKILL)
            except Exception as e:
                print(f"⚠️ Error stopping web app: {e}")
    
    def run(self):
        """Main coordination logic"""
        try:
            print("🎯 Teams Bot Web Integration Coordinator")
            print("=" * 50)
            
            # Start web application first
            if not self.start_web_app():
                return 1
            
            # Small delay to ensure web app is stable
            time.sleep(2)
            
            # Start Teams bot
            if not self.start_teams_bot():
                return 1
            
            # Monitor both processes
            self.monitor_processes()
            
            return 0
            
        except Exception as e:
            print(f"❌ Coordinator error: {e}")
            return 1
        
        finally:
            self.stop_processes()

def main():
    """Entry point"""
    coordinator = TeamsBotCoordinator()
    return coordinator.run()

if __name__ == "__main__":
    sys.exit(main())
