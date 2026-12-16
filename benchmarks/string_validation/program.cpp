#include <iostream>
#include <string>
using namespace std;

int main() {
    string s;
    cin >> s;
    int length = s.size();
    int first = s[0];
    if (first > 57 && length >= 3 && length <= 10) cout << "YES";
    else cout << "NO";
}
