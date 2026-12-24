#include <bits/stdc++.h>
using namespace std;

using ll = long long;
//출근부 이름 사전 역순 저장
set<string, greater<string>> activeEmployees;

// void parseLog(string log){

//         //1. 파싱
//         char* logptr;

//         //1. 이름 파싱
//         string name;
//         ll size = log.size();
//         for(int i=0; i<size; ++i){
//             if(log[i] != ' '){
//                 name += log[i];

//             }
//             else{
//                 logptr = &log[i];
//                 break;
//             }
//         }
        
        
//         //2. 명령어 구분
//         ++logptr;
//         if(*logptr == 'e'){
//             activeEmployees.insert(name);

//             //cout << name << "출근 \n";
//         }
//         else if(*logptr == 'l'){
//             activeEmployees.erase(name);
//             //cout << name << "퇴근 \n";
//         }

// }

int main() {
    ios::sync_with_stdio(false);
    cin.tie(nullptr);

    ll n;
    cin >> n;

    string name;
    string log;

    for(int i=0; i<n; ++i){
        cin >> name >> log;

        if(log[0] == 'e'){
            activeEmployees.insert(name);
            //cout << name << "출근 \n";
        }
        else if(log[0] == 'l'){
            activeEmployees.erase(name);
            //cout << name << "퇴근 \n";
        }
    }
    
    //결과 출력
    for(string name : activeEmployees){
        cout << name << "\n";
    }


    return 0;
}
