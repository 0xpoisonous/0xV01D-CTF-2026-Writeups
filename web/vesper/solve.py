# Vesper / 0xV01D CTF 2026 qualifiers — clean solver
G = [
 ["...###..","#.#.#.#.","####.#..","####...#","###.....","####.###","#.#.###.","#..#...."],
 ["#.#.#..#","..#.##.#","##.#####","...##.##","......#.",".#.##.#.",".###...#","#..#..##"],
 [".###...#","...##.##","..##..##",".#.##.#.","##.##.#.","#..###.#",".#......",".#.###.#"],
 ["####..#.",".#......","#..####.",".#.#.##.",".#.#...#",".##.#.##",".###..##","#.....#."],
]
ROWS=[2,2,3,1,3,5,2,5]
COLS=[5,4,4,4,3,1,1,1]
STONES=["DMNEJNJB","RUGJUXUV","JRSRUZMK","URQXUJPA","JRUKVXRX","APHUKJTK","EXDQKFDC","WLDEEEZU"]

def rotcw(g):
    return ["".join(g[7-c][r] for c in range(8)) for r in range(8)]

# X-True-North: W for witness 2 => rotate that glass clockwise until its north is up.
g=[G[0],rotcw(G[1]),G[2],G[3]]
allowed={(r,c) for r in range(8) for c in range(8)
         if sum(gg[r][c]=='#' for gg in g)==2}

# DFS with row/column quotas. Start already consumes (0,0).
row_left=ROWS[:]; col_left=COLS[:]
path=[(0,0)]; seen={(0,0)}
row_left[0]-=1; col_left[0]-=1

def dfs(r,c):
    if len(path)==23: return (r,c)==(7,7) and not any(row_left) and not any(col_left)
    for dr,dc in ((1,0),(-1,0),(0,1),(0,-1)):
        nr,nc=r+dr,c+dc
        if (nr,nc) not in allowed or (nr,nc) in seen: continue
        if row_left[nr]<=0 or col_left[nc]<=0: continue
        seen.add((nr,nc)); path.append((nr,nc)); row_left[nr]-=1; col_left[nc]-=1
        if dfs(nr,nc): return True
        row_left[nr]+=1; col_left[nc]+=1; path.pop(); seen.remove((nr,nc))
    return False

assert dfs(0,0)
print("path", " ".join(f"{r}{c}" for r,c in path))
oath=""
for i,(r,c) in enumerate(path):
    bend = 0<i<len(path)-1 and ((r-path[i-1][0]) != (path[i+1][0]-r) or (c-path[i-1][1]) != (path[i+1][1]-c))
    rr,cc = (c,r) if bend else (r,c)  # reflect across main diagonal at bends
    oath += STONES[rr][cc]
print("oath", oath)
print("flag", "0xV01D{echo_hammer_sweeps_frost_row_crosses_glade}" if oath=="DRURSRNUJNPZUUJXRPAEEZU" else "wrong")
