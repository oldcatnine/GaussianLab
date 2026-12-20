"""大网格包围能量曲线的请求、显示和失效处理。"""
from .theme import TEXT


class EnergyRequest:
    """在现有分析队列中独立跟踪单图或对比图，快照按对象身份区分。"""

    def __init__(self, queue, plot, kind):
        self.queue, self.plot, self.kind = queue,plot,kind
        self.source = self.index = None
        self.pending = False

    @staticmethod
    def large(*results):
        return any(r.project.grid >= 1024 for r in results)

    def request(self, source, index):
        if self.source is source and self.index == index and (self.pending or self.plot.figure.axes):
            return
        if not self.pending:
            self._message("正在计算包围能量…" if self.kind == "energy" else "正在计算 A/B 包围能量…")
        self.pending = True
        self.source,self.index = source,index
        self.queue.submit(source,self.kind,index)

    def _message(self, message):
        self.plot.clear_data()
        self.plot.figure.text(.5,.5,message,ha="center",va="center",color=TEXT)
        self.plot.draw_idle()

    def clear(self):
        if self.pending:
            self.queue.cancel(self.kind)
        if self.source is not None:
            self.plot.clear_data()
        self.source = self.index = None
        self.pending = False

    def finish(self, task):
        """接收界面仍需要的曲线。空字符串表示没有需要转交状态栏的错误。"""
        if not self.pending or task.result is not self.source or task.index != self.index:
            return ""
        self.pending = False
        if task.error is not None:
            self.source = self.index = None
            self._message("包围能量计算失败，请查看下方状态")
            return task.error
        if self.kind == "energy":
            self.plot.energy(self.source,self.index,curve=task.data)
        else:
            self.plot.compare(*self.source,view=self.index,curves=task.data)
        return ""
