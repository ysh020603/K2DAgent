// Exact implementation of the frozen Python fallback's A* traversal.
// No fast-math: priorities, neighbor order, strict improvements and heap ties
// intentionally match heapq tuples (priority, (x, y)).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <queue>
#include <vector>
struct Node { double priority; int x,y; };
struct Later {
  bool operator()(const Node& a,const Node& b) const {
    if(a.priority!=b.priority) return a.priority>b.priority;
    if(a.x!=b.x) return a.x>b.x;
    return a.y>b.y;
  }
};
extern "C" int exact_path(const int16_t* maze,const double* influence,int w,int h,
 int sx,int sy,int ex,int ey,int large,int use_influence,double accuracy,
 int has_window,double xl,double yl,double xh,double yh,int has_distance,double distance,
 int* output,double* result) {
 try {
  const double inf=std::numeric_limits<double>::infinity();*result=inf;
  auto inside=[&](int x,int y){return x>=0&&x<w&&y>=0&&y<h;};
  auto pass=[&](int x,int y){
    if(!inside(x,y)||maze[x*h+y]<=0)return false;
    if(!large)return true;
    return inside(x+1,y+1)&&maze[(x+1)*h+y]>0&&maze[x*h+y+1]>0&&maze[(x+1)*h+y+1]>0;
  };
  if(!inside(sx,sy)||!inside(ex,ey))return 0;
  auto nearest=[&](int& px,int& py){
    if(pass(px,py))return;
    for(int radius=1;radius<std::max(w,h);radius++)
      for(int x=px-radius;x<px+radius+1;x++)
        for(int y=py-radius;y<py+radius+1;y++)
          if(pass(x,y)){px=x;py=y;return;}
  };
  nearest(sx,sy);nearest(ex,ey);
  const double diagonal=std::sqrt(2.0);
  auto heuristic=[&](int x,int y){int dx=std::abs(x-ex),dy=std::abs(y-ey);return std::max(dx,dy)+(diagonal-1)*std::min(dx,dy);};
  int start=sx*h+sy,target=ex*h+ey;
  std::vector<double> cost(w*h,inf);std::vector<int> parent(w*h,-2);
  std::priority_queue<Node,std::vector<Node>,Later> frontier;
  cost[start]=0;parent[start]=-1;frontier.push({0.,sx,sy});bool found=false;
  while(!frontier.empty()) {
    Node cur=frontier.top();frontier.pop();int current=cur.x*h+cur.y;
    if(current==target||(has_distance&&heuristic(cur.x,cur.y)<=distance)){target=current;found=true;break;}
    for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++) {
      if(dx==0&&dy==0)continue;
      int x=cur.x+dx,y=cur.y+dy;
      if(has_window&&!(xl<=x&&x<=xh&&yl<=y&&y<=yh))continue;
      if(!pass(x,y))continue;
      int next=x*h+y;double step=(dx&&dy)?diagonal:1.;double extra=use_influence?std::max(0.,influence[next]):0.;
      double next_cost=cost[current]+step+extra;
      if(parent[next]==-2||next_cost<cost[next]) {
        cost[next]=next_cost;parent[next]=current;
        frontier.push({next_cost+heuristic(x,y)*std::max(.01,accuracy),x,y});
      }
    }
  }
  if(!found)return 0;
  std::vector<int> path;int current=target;
  while(current!=-1){path.push_back(current);current=parent[current];if(path.size()>static_cast<size_t>(w*h))return -2;}
  std::reverse(path.begin(),path.end());int n=0;
  for(int index:path){output[2*n]=index/h;output[2*n+1]=index%h;n++;}
  *result=cost[target];return n;
 } catch(...) {return -1;}
}
