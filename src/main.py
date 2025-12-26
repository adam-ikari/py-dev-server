import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import http.server
import socketserver
import threading
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path


class ProxyHTTPRequestHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, proxy_rules=None, **kwargs):
        self.proxy_rules = proxy_rules or {}
        super().__init__(*args, **kwargs)
    
    def do_GET(self):
        # 检查是否有匹配的转发规则
        for path, target in self.proxy_rules.items():
            if self.path.startswith(path):
                self.proxy_request(path, target)
                return
        
        # 如果没有匹配的转发规则，使用默认处理
        super().do_GET()
    
    def do_POST(self):
        # 检查是否有匹配的转发规则
        for path, target in self.proxy_rules.items():
            if self.path.startswith(path):
                self.proxy_request(path, target)
                return
        
        # 如果没有匹配的转发规则，返回404
        self.send_response(404)
        self.end_headers()
        self.wfile.write(b'Not Found')
    
    def proxy_request(self, rule_path, target_url):
        try:
            # 构建目标URL
            target_path = self.path[len(rule_path):]
            if not target_path.startswith('/'):
                target_path = '/' + target_path
            full_target_url = target_url.rstrip('/') + target_path
            
            # 获取查询参数
            if '?' in self.path:
                query_part = self.path.split('?', 1)[1]
                if '?' in full_target_url:
                    full_target_url += '&' + query_part
                else:
                    full_target_url += '?' + query_part
            
            # 创建请求
            req = urllib.request.Request(full_target_url)
            
            # 复制请求头
            for header, value in self.headers.items():
                if header.lower() != 'host':  # 不复制Host头
                    req.add_header(header, value)
            
            # 获取请求体（POST请求）
            content_length = int(self.headers.get('Content-Length', 0))
            if content_length > 0:
                req.data = self.rfile.read(content_length)
            
            # 发送请求
            with urllib.request.urlopen(req) as response:
                # 复制响应状态
                self.send_response(response.getcode())
                
                # 复制响应头
                for header, value in response.headers.items():
                    if header.lower() not in ['connection', 'transfer-encoding']:
                        self.send_header(header, value)
                self.end_headers()
                
                # 复制响应体
                self.wfile.write(response.read())
                
        except urllib.error.HTTPError as e:
            self.send_response(e.code)
            self.end_headers()
            self.wfile.write(str(e).encode())
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(f'Proxy Error: {str(e)}'.encode())
    
    def log_message(self, format, *args):
        # 禁用默认日志输出，我们会在GUI中显示
        pass


class HTTPServerManager:
    def __init__(self):
        self.server = None
        self.server_thread = None
        self.proxy_rules = {}
    
    def set_proxy_rules(self, rules):
        """设置转发规则"""
        self.proxy_rules = {}
        for rule in rules:
            if ' -> ' in rule:
                path, target = rule.split(' -> ', 1)
                self.proxy_rules[path.strip()] = target.strip()
    
    def start_server(self, directory, port, log_callback=None):
        """启动HTTP服务器"""
        if self.server:
            return False, "服务器已在运行"
        
        try:
            # 切换到指定目录
            target_dir = Path(directory)
            if not target_dir.exists() or not target_dir.is_dir():
                return False, "指定的目录不存在或不是有效目录"
            
            # 创建服务器
            handler = lambda *args, **kwargs: ProxyHTTPRequestHandler(
                *args, proxy_rules=self.proxy_rules, **kwargs
            )
            
            self.server = socketserver.TCPServer(("", port), handler)
            
            # 切换工作目录
            original_cwd = Path.cwd()
            import os
            os.chdir(directory)
            
            def server_run():
                try:
                    if log_callback:
                        log_callback(f"服务器启动在端口 {port}，目录: {directory}")
                        if self.proxy_rules:
                            log_callback("转发规则:")
                            for path, target in self.proxy_rules.items():
                                log_callback(f"  {path} -> {target}")
                    self.server.serve_forever()
                except Exception as e:
                    if log_callback:
                        log_callback(f"服务器错误: {str(e)}")
                finally:
                    # 恢复原始工作目录
                    os.chdir(original_cwd)
            
            # 在新线程中启动服务器
            self.server_thread = threading.Thread(target=server_run, daemon=True)
            self.server_thread.start()
            
            return True, f"服务器成功启动在端口 {port}"
            
        except Exception as e:
            return False, f"启动服务器失败: {str(e)}"
    
    def stop_server(self):
        """停止HTTP服务器"""
        if not self.server:
            return False, "服务器未运行"
        
        try:
            self.server.shutdown()
            self.server.server_close()
            self.server = None
            self.server_thread = None
            return True, "服务器已停止"
        except Exception as e:
            return False, f"停止服务器失败: {str(e)}"


def main():
    # 创建主窗口
    root = tk.Tk()
    root.title("PyDevServer GUI")
    root.geometry("600x500")
    root.resizable(True, True)
    
    # 设置窗口居中
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    # 创建服务器管理器
    server_manager = HTTPServerManager()
    
    # 服务器状态变量
    server_running = False
    selected_directory = tk.StringVar(value="未选择目录")
    port_number = tk.StringVar(value="8000")
    
    # 创建主框架
    main_frame = ttk.Frame(root, padding="10")
    main_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
    
    # 配置网格权重，使组件能够随窗口调整大小
    root.columnconfigure(0, weight=1)
    root.rowconfigure(0, weight=1)
    main_frame.columnconfigure(1, weight=1)
    
    # 标题标签
    title_label = ttk.Label(main_frame, text="PyDevServer", font=("Arial", 16, "bold"))
    title_label.grid(row=0, column=0, columnspan=3, pady=(0, 20))
    
    # 状态标签
    status_label = ttk.Label(main_frame, text="服务器状态: 未启动", foreground="red")
    status_label.grid(row=1, column=0, columnspan=3, sticky=tk.W, pady=(0, 10))
    
    # 目录选择框架
    dir_frame = ttk.LabelFrame(main_frame, text="服务目录设置", padding="5")
    dir_frame.grid(row=2, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
    dir_frame.columnconfigure(0, weight=1)
    
    # 目录选择
    ttk.Label(dir_frame, text="选择目录:").grid(row=0, column=0, sticky=tk.W, pady=(0, 5))
    dir_display = ttk.Label(dir_frame, textvariable=selected_directory, foreground="blue")
    dir_display.grid(row=1, column=0, sticky=(tk.W, tk.E), pady=(0, 5))
    
    def select_directory():
        directory = filedialog.askdirectory(title="选择要启动HTTP服务的目录")
        if directory:
            selected_directory.set(directory)
    
    browse_button = ttk.Button(dir_frame, text="浏览...", command=select_directory)
    browse_button.grid(row=1, column=1, padx=(5, 0))
    
    # 端口设置
    ttk.Label(dir_frame, text="端口号:").grid(row=2, column=0, sticky=tk.W, pady=(5, 0))
    port_entry = ttk.Entry(dir_frame, textvariable=port_number, width=10)
    port_entry.grid(row=2, column=1, sticky=tk.W, pady=(5, 0), padx=(5, 0))
    
    # 请求转发框架
    proxy_frame = ttk.LabelFrame(main_frame, text="请求转发设置", padding="5")
    proxy_frame.grid(row=3, column=0, columnspan=3, sticky=(tk.W, tk.E), pady=(0, 10))
    proxy_frame.columnconfigure(1, weight=1)
    
    # 转发规则列表
    ttk.Label(proxy_frame, text="转发规则:").grid(row=0, column=0, columnspan=3, sticky=tk.W, pady=(0, 5))
    
    # 创建转发规则列表框和滚动条
    proxy_list_frame = ttk.Frame(proxy_frame)
    proxy_list_frame.grid(row=1, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(0, 5))
    proxy_list_frame.columnconfigure(0, weight=1)
    proxy_list_frame.rowconfigure(0, weight=1)
    
    proxy_listbox = tk.Listbox(proxy_list_frame, height=4)
    proxy_scrollbar = ttk.Scrollbar(proxy_list_frame, orient=tk.VERTICAL, command=proxy_listbox.yview)
    proxy_listbox.configure(yscrollcommand=proxy_scrollbar.set)
    
    proxy_listbox.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
    proxy_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
    
    # 转发规则输入
    path_var = tk.StringVar()
    target_var = tk.StringVar()
    
    ttk.Label(proxy_frame, text="路径:").grid(row=2, column=0, sticky=tk.W, pady=(5, 2))
    path_entry = ttk.Entry(proxy_frame, textvariable=path_var)
    path_entry.grid(row=2, column=1, sticky=(tk.W, tk.E), pady=(5, 2), padx=(5, 0))
    
    ttk.Label(proxy_frame, text="目标地址:").grid(row=3, column=0, sticky=tk.W, pady=(2, 5))
    target_entry = ttk.Entry(proxy_frame, textvariable=target_var)
    target_entry.grid(row=3, column=1, sticky=(tk.W, tk.E), pady=(2, 5), padx=(5, 0))
    
    def add_proxy_rule():
        path = path_var.get().strip()
        target = target_var.get().strip()
        if path and target:
            rule = f"{path} -> {target}"
            proxy_listbox.insert(tk.END, rule)
            path_var.set("")
            target_var.set("")
        else:
            messagebox.showwarning("输入错误", "请填写完整的路径和目标地址")
    
    def remove_proxy_rule():
        selection = proxy_listbox.curselection()
        if selection:
            proxy_listbox.delete(selection[0])
    
    # 转发规则按钮
    proxy_button_frame = ttk.Frame(proxy_frame)
    proxy_button_frame.grid(row=4, column=0, columnspan=3, pady=(5, 0))
    
    add_proxy_button = ttk.Button(proxy_button_frame, text="添加规则", command=add_proxy_rule)
    add_proxy_button.grid(row=0, column=0, padx=2)
    
    remove_proxy_button = ttk.Button(proxy_button_frame, text="删除规则", command=remove_proxy_rule)
    remove_proxy_button.grid(row=0, column=1, padx=2)
    
    # 按钮框架
    button_frame = ttk.Frame(main_frame)
    button_frame.grid(row=4, column=0, columnspan=3, pady=10)
    
    def log_callback(message):
        """日志回调函数，将消息显示在日志区域"""
        info_text.config(state=tk.NORMAL)
        info_text.insert(tk.END, f"[{threading.current_thread().name}] {message}\n")
        info_text.see(tk.END)
        info_text.config(state=tk.DISABLED)
        root.update_idletasks()
    
    def on_start_click():
        nonlocal server_running
        if selected_directory.get() == "未选择目录":
            messagebox.showwarning("目录未选择", "请先选择要启动HTTP服务的目录")
            return
        
        try:
            port = int(port_number.get())
            if port < 1 or port > 65535:
                raise ValueError("端口号必须在1-65535之间")
        except ValueError as e:
            messagebox.showerror("端口错误", f"端口号无效: {e}")
            return
        
        # 设置转发规则
        proxy_rules = [proxy_listbox.get(i) for i in range(proxy_listbox.size())]
        server_manager.set_proxy_rules(proxy_rules)
        
        # 启动服务器
        success, message = server_manager.start_server(
            selected_directory.get(), 
            port, 
            log_callback
        )
        
        if success:
            server_running = True
            status_label.config(text=f"服务器状态: 已运行 (端口: {port})", foreground="green")
            log_callback(message)
        else:
            messagebox.showerror("启动失败", message)
    
    def on_stop_click():
        nonlocal server_running
        success, message = server_manager.stop_server()
        
        if success:
            server_running = False
            status_label.config(text="服务器状态: 已停止", foreground="red")
            log_callback(message)
        else:
            messagebox.showerror("停止失败", message)
    
    def on_exit_click():
        if server_running:
            if messagebox.askokcancel("确认退出", "服务器正在运行，确定要退出吗？"):
                on_stop_click()
                root.quit()
        else:
            root.quit()
    
    # 创建按钮
    start_button = ttk.Button(button_frame, text="启动服务器", command=on_start_click)
    start_button.grid(row=0, column=0, padx=5)
    
    stop_button = ttk.Button(button_frame, text="停止服务器", command=on_stop_click)
    stop_button.grid(row=0, column=1, padx=5)
    
    exit_button = ttk.Button(button_frame, text="退出", command=on_exit_click)
    exit_button.grid(row=0, column=2, padx=5)
    
    # 日志显示区域
    log_frame = ttk.LabelFrame(main_frame, text="服务器日志", padding="5")
    log_frame.grid(row=5, column=0, columnspan=3, sticky=(tk.W, tk.E, tk.N, tk.S), pady=(10, 0))
    log_frame.columnconfigure(0, weight=1)
    log_frame.rowconfigure(0, weight=1)
    
    # 创建日志文本框和滚动条
    log_text_frame = ttk.Frame(log_frame)
    log_text_frame.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
    log_text_frame.columnconfigure(0, weight=1)
    log_text_frame.rowconfigure(0, weight=1)
    
    info_text = tk.Text(log_text_frame, height=8, width=50, wrap=tk.WORD)
    log_scrollbar = ttk.Scrollbar(log_text_frame, orient=tk.VERTICAL, command=info_text.yview)
    info_text.configure(yscrollcommand=log_scrollbar.set)
    
    info_text.grid(row=0, column=0, sticky=(tk.W, tk.E, tk.N, tk.S))
    log_scrollbar.grid(row=0, column=1, sticky=(tk.N, tk.S))
    
    # 清除日志按钮
    def clear_log():
        info_text.config(state=tk.NORMAL)
        info_text.delete(1.0, tk.END)
        info_text.config(state=tk.DISABLED)
    
    clear_button = ttk.Button(log_frame, text="清除日志", command=clear_log)
    clear_button.grid(row=1, column=0, pady=(5, 0))
    
    # 初始化日志
    info_text.insert(tk.END, "欢迎使用 PyDevServer GUI!\n")
    info_text.insert(tk.END, "功能说明:\n")
    info_text.insert(tk.END, "• 选择目录: 选择要启动HTTP服务的目录\n")
    info_text.insert(tk.END, "• 设置端口: 配置HTTP服务器监听的端口\n")
    info_text.insert(tk.END, "• 转发规则: 设置特定路径的请求转发到指定地址\n")
    info_text.insert(tk.END, "• 启动/停止: 控制HTTP服务器的运行状态\n\n")
    info_text.config(state=tk.DISABLED)
    
    # 配置日志区域的网格权重
    main_frame.rowconfigure(5, weight=1)
    
    # 运行主循环
    root.mainloop()


if __name__ == "__main__":
    main()
