
(function(){
    window.Chessboard = function(id, cfg){
        var el = document.getElementById(id);
        el.innerHTML = "<div style='color:white;padding:20px;'>Chessboard Loaded (Static Demo)</div>";
        return { position:function(){}, resize:function(){} };
    };
})();
