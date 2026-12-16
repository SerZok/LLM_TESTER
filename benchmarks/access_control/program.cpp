#include <iostream>
#include <string>
using namespace std;

int main() {
    int role, owner, active;
    cin >> role >> owner >> active;
    bool allow = false;
    if (active == 1) {
        if (role == 2 || role == 1 && owner == 1) allow = true;
    }
    cout << (allow ? "YES" : "NO");
}
